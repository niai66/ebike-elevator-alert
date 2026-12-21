import argparse
import getpass
from pathlib import Path
import sys

from sqlalchemy import select
from sqlalchemy.exc import OperationalError


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from app.core.security import hash_password  # noqa: E402
from app.db.session import get_session_factory  # noqa: E402
from app.models.user import User  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="创建系统管理员")
    parser.add_argument("--username", default="admin")
    parser.add_argument(
        "--role",
        choices=("admin", "operator"),
        default="admin",
    )
    parser.add_argument(
        "--update-password",
        action="store_true",
        help="用户已存在时更新密码并递增 token_version",
    )
    return parser.parse_args()


def read_password() -> str:
    password = getpass.getpass("请输入密码（至少 8 位）: ")
    if len(password) < 8:
        raise SystemExit("密码至少需要 8 位")
    confirmation = getpass.getpass("请再次输入密码: ")
    if password != confirmation:
        raise SystemExit("两次输入的密码不一致")
    return password


def main() -> None:
    args = parse_args()
    password = read_password()
    encoded_password = hash_password(password)

    session_factory = get_session_factory()
    with session_factory() as db:
        try:
            user = db.scalar(
                select(User).where(User.username == args.username)
            )
            if user is not None and not args.update_password:
                raise SystemExit(
                    f"用户 {args.username} 已存在；"
                    "如需重置密码请添加 --update-password"
                )

            if user is None:
                user = User(
                    username=args.username,
                    password_hash=encoded_password,
                    role=args.role,
                    status=1,
                    token_version=1,
                )
                db.add(user)
                message = f"管理员已创建: {args.username}"
            else:
                user.password_hash = encoded_password
                user.role = args.role
                user.token_version += 1
                message = f"用户密码已更新: {args.username}"
            db.commit()
        except OperationalError as exc:
            db.rollback()
            print(
                "数据库连接或表结构不可用，请先执行 "
                "`alembic upgrade head`。",
                file=sys.stderr,
            )
            raise SystemExit(2) from exc

    print(message)


if __name__ == "__main__":
    main()

