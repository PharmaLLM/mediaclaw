import argparse
import getpass
from sqlite3 import IntegrityError
from pydantic import ValidationError

from api.editorial import MemberInput
from models.editorial_migrations import migrate_editorial
from services.editorial_identity import create_member


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="创建 MediaClaw 内容运营后台管理员")
    parser.add_argument("username")
    parser.add_argument("--name", default="平台管理员")
    args = parser.parse_args()
    password = getpass.getpass("密码（至少 12 字符）：")
    if password != getpass.getpass("确认密码："):
        parser.exit(1, "密码不一致\n")
    try:
        member = MemberInput(username=args.username, name=args.name, password=password, role="admin")
    except ValidationError as error:
        reasons = "; ".join(f'{item["loc"][0]}: {item["msg"]}' for item in error.errors(include_input=False))
        parser.exit(1, f"{reasons}\n")
    migrate_editorial()
    try:
        create_member(member.username, member.name, member.password, member.role)
    except IntegrityError:
        parser.exit(1, "账号已存在\n")
    print(f"已创建管理员 {member.username}")
