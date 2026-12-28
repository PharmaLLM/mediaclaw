"""
Skills API - 测试和查询 Skill 系统
"""
from fastapi import APIRouter
from services.skill_loader import skill_loader

router = APIRouter(prefix="/api/skills", tags=["skills"])


@router.get("/list")
async def list_skills():
    """列出所有可用 Skill（L1 层：仅 name + description）"""
    skills = skill_loader.list_skills()
    total_tokens = skill_loader.get_total_l1_token_estimate()
    return {
        "success": True,
        "count": len(skills),
        "total_l1_tokens": total_tokens,
        "skills": [
            {
                "name": s.name,
                "description": s.description,
                "token_estimate": s.token_estimate,
                "directory": s.directory,
            }
            for s in skills
        ],
    }


@router.get("/{skill_name}/info")
async def get_skill_info(skill_name: str):
    """获取单个 Skill 的完整信息摘要"""
    info = skill_loader.get_skill_info(skill_name)
    if not info:
        return {"success": False, "error": f"Skill '{skill_name}' not found"}
    return {"success": True, "data": info}


@router.get("/{skill_name}/content")
async def get_skill_content(skill_name: str):
    """激活 Skill 并加载完整指令（L2 层）"""
    content = skill_loader.activate_skill(skill_name)
    if not content:
        return {"success": False, "error": f"Skill '{skill_name}' not found or invalid"}
    return {
        "success": True,
        "data": {
            "name": content.name,
            "total_lines": content.total_lines,
            "references": content.references_available,
            "assets": content.assets_available,
            "body_preview": content.body[:500],
        },
    }


@router.get("/agent/{agent_name}")
async def get_agent_skills(agent_name: str):
    """获取指定 Agent 关联的所有 Skills"""
    from agents.base import AgentRegistry
    from services.orchestrator import _ensure_agents_registered

    _ensure_agents_registered()

    agent_cls = AgentRegistry.get_by_name(agent_name)
    if not agent_cls:
        return {"success": False, "error": f"Agent '{agent_name}' not found"}

    try:
        agent = agent_cls()
        skill_names = agent.skills if hasattr(agent, 'skills') else []
        skills_info = []
        for skill_name in skill_names:
            info = skill_loader.get_skill_info(skill_name)
            if info:
                skills_info.append(info)
        return {"success": True, "agent": agent_name, "skills": skills_info}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/{skill_name}/resource/{resource_path:path}")
async def load_skill_resource(skill_name: str, resource_path: str):
    """按需加载 Skill 参考资源（L3 层）"""
    resource = skill_loader.load_resource(skill_name, resource_path)
    if not resource:
        return {"success": False, "error": f"Resource '{resource_path}' not found in '{skill_name}'"}
    return {
        "success": True,
        "data": {
            "name": resource.name,
            "size_bytes": resource.size_bytes,
            "lines": resource.lines,
            "content": resource.content,
        },
    }
