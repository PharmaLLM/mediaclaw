"""
渐进式 Skill 加载器

实现三层渐进式加载机制：
L1 目录层（name + description）→ 会话启动时加载 ~50-100 tokens/Skill
L2 指令层（SKILL.md body）→ Skill 被激活时加载
L3 资源层（references/、assets/）→ 指令引用时按需加载
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from loguru import logger


@dataclass
class SkillMetadata:
    """L1 层 - 轻量级 Skill 元数据（会话启动时加载）"""
    name: str
    description: str
    directory: str
    _token_estimate: int = 0

    @property
    def token_estimate(self) -> int:
        """估算 description 的 token 数（粗略：中文字符数 / 1.5）"""
        if self._token_estimate == 0:
            self._token_estimate = max(1, len(self.description) // 2)
        return self._token_estimate


@dataclass
class SkillContent:
    """L2 层 - 完整 Skill 指令（Skill 被激活时加载）"""
    name: str
    yaml_frontmatter: str
    body: str
    total_lines: int
    references_available: list[str] = field(default_factory=list)
    assets_available: list[str] = field(default_factory=list)


@dataclass
class SkillResource:
    """L3 层 - 参考资源（按需加载）"""
    name: str
    file_path: str
    content: str
    size_bytes: int
    lines: int


class SkillLoader:
    """
    渐进式 Skill 加载器
    
    使用示例：
        loader = SkillLoader()
        
        # L1: 获取所有 Skill 的 name + description（会话启动时）
        metadata_list = loader.list_skills()
        # → 仅加载 ~50-100 tokens/Skill
        
        # L2: 激活特定 Skill，加载完整指令
        content = loader.activate_skill("pharma-compliance-reviewer")
        # → 仅在被激活时加载
        
        # L3: 按需加载参考文件
        resource = loader.load_resource("pharma-compliance-reviewer", "references/banned-words.md")
        # → 仅在指令引用时加载
    """

    def __init__(self, skills_dir: str | None = None):
        if skills_dir is None:
            skills_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "skills")
        self.skills_dir = Path(skills_dir)
        self._metadata_cache: dict[str, SkillMetadata] = {}
        self._content_cache: dict[str, SkillContent] = {}
        self._resource_cache: dict[str, SkillResource] = {}
        self._discovery_complete = False

    def _discover_skills(self):
        """扫描 skills 目录，发现所有可用的 Skill"""
        if self._discovery_complete:
            return
        
        if not self.skills_dir.exists():
            logger.warning(f"Skills directory not found: {self.skills_dir}")
            self._discovery_complete = True
            return
        
        for entry in sorted(self.skills_dir.iterdir()):
            if not entry.is_dir():
                continue
            
            skill_file = entry / "SKILL.md"
            if not skill_file.exists():
                logger.debug(f"No SKILL.md in {entry.name}, skipping")
                continue
            
            try:
                with open(skill_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Parse YAML frontmatter
                match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
                if not match:
                    logger.warning(f"Invalid YAML frontmatter in {entry.name}")
                    continue
                
                yaml_block = match.group(1)
                
                name_match = re.search(r'^name:\s*(.+)$', yaml_block, re.MULTILINE)
                desc_match = re.search(r'^description:\s*(.+)$', yaml_block, re.MULTILINE)
                
                name = name_match.group(1).strip() if name_match else entry.name
                description = desc_match.group(1).strip() if desc_match else ""
                
                self._metadata_cache[name] = SkillMetadata(
                    name=name,
                    description=description,
                    directory=entry.name,
                )
                
                logger.debug(f"Discovered skill: {name}")
                
            except Exception as e:
                logger.error(f"Failed to load skill {entry.name}: {e}")
        
        self._discovery_complete = True
        logger.info(f"Skill discovery complete: {len(self._metadata_cache)} skills found")

    def list_skills(self) -> list[SkillMetadata]:
        """L1 层 - 列出所有可用 Skill（仅 name + description）"""
        self._discover_skills()
        skills = list(self._metadata_cache.values())
        
        total_tokens = sum(s.token_estimate for s in skills)
        logger.info(f"L1 load: {len(skills)} skills, ~{total_tokens} tokens")
        
        return skills

    def get_skill_descriptions(self) -> list[dict]:
        """获取所有 Skill 的 name + description（用于 AI 路由匹配）"""
        self._discover_skills()
        return [
            {"name": s.name, "description": s.description, "token_estimate": s.token_estimate}
            for s in self._metadata_cache.values()
        ]

    def activate_skill(self, name: str) -> Optional[SkillContent]:
        """L2 层 - 激活特定 Skill，加载完整指令"""
        self._discover_skills()
        
        if name in self._content_cache:
            return self._content_cache[name]
        
        if name not in self._metadata_cache:
            logger.warning(f"Skill not found: {name}")
            return None
        
        metadata = self._metadata_cache[name]
        skill_file = self.skills_dir / metadata.directory / "SKILL.md"
        
        try:
            with open(skill_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            match = re.match(r'^---\n(.*?)\n---\n', content, re.DOTALL)
            if not match:
                logger.error(f"Invalid YAML frontmatter in {name}")
                return None
            
            yaml_block = match.group(1)
            body = content[match.end():]
            total_lines = content.count('\n') + 1
            
            # Check for references and assets
            refs_dir = self.skills_dir / metadata.directory / "references"
            refs = []
            if refs_dir.exists():
                refs = [f.name for f in refs_dir.iterdir() if f.is_file()]
            
            assets_dir = self.skills_dir / metadata.directory / "assets"
            assets = []
            if assets_dir.exists():
                assets = [f.name for f in assets_dir.iterdir() if f.is_file()]
            
            skill_content = SkillContent(
                name=name,
                yaml_frontmatter=yaml_block,
                body=body,
                total_lines=total_lines,
                references_available=refs,
                assets_available=assets,
            )
            
            self._content_cache[name] = skill_content
            body_tokens = len(body) // 2  # rough estimate
            logger.info(f"L2 activate: {name}, ~{body_tokens} tokens, {total_lines} lines")
            
            return skill_content
            
        except Exception as e:
            logger.error(f"Failed to activate skill {name}: {e}")
            return None

    def load_resource(self, skill_name: str, resource_path: str) -> Optional[SkillResource]:
        """L3 层 - 按需加载参考资源"""
        self._discover_skills()
        
        cache_key = f"{skill_name}:{resource_path}"
        if cache_key in self._resource_cache:
            return self._resource_cache[cache_key]
        
        if skill_name not in self._metadata_cache:
            logger.warning(f"Skill not found: {skill_name}")
            return None
        
        metadata = self._metadata_cache[skill_name]
        if ".." in resource_path or resource_path.startswith("/"):
            raise ValueError(f"Invalid resource path: {resource_path}")
        resource_file = self.skills_dir / metadata.directory / resource_path
        resolved = resource_file.resolve()
        if not str(resolved).startswith(str(self.skills_dir.resolve())):
            raise ValueError(f"Resource path escapes skills directory: {resource_path}")
        
        if not resource_file.exists():
            logger.warning(f"Resource not found: {skill_name}/{resource_path}")
            return None
        
        try:
            with open(resource_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            size_bytes = resource_file.stat().st_size
            lines = content.count('\n') + 1
            
            resource = SkillResource(
                name=resource_path,
                file_path=str(resource_file),
                content=content,
                size_bytes=size_bytes,
                lines=lines,
            )
            
            self._resource_cache[cache_key] = resource
            logger.info(f"L3 load: {skill_name}/{resource_path}, {size_bytes} bytes, {lines} lines")
            
            return resource
            
        except Exception as e:
            logger.error(f"Failed to load resource {skill_name}/{resource_path}: {e}")
            return None

    def get_skill_info(self, name: str) -> dict:
        """获取 Skill 的完整信息摘要（用于调试和管理）"""
        self._discover_skills()
        
        if name not in self._metadata_cache:
            return {}
        
        metadata = self._metadata_cache[name]
        
        refs_dir = self.skills_dir / metadata.directory / "references"
        refs = []
        if refs_dir.exists():
            refs = [
                {"name": f.name, "size": f.stat().st_size}
                for f in refs_dir.iterdir() if f.is_file()
            ]
        
        assets_dir = self.skills_dir / metadata.directory / "assets"
        assets = []
        if assets_dir.exists():
            assets = [
                {"name": f.name, "size": f.stat().st_size}
                for f in assets_dir.iterdir() if f.is_file()
            ]
        
        return {
            "name": metadata.name,
            "description": metadata.description,
            "directory": metadata.directory,
            "token_estimate": metadata.token_estimate,
            "references": refs,
            "assets": assets,
        }

    def get_total_l1_token_estimate(self) -> int:
        """估算加载所有 Skill L1 层所需的总 token 数"""
        self._discover_skills()
        return sum(s.token_estimate for s in self._metadata_cache.values())


# Singleton instance
skill_loader = SkillLoader()
