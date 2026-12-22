import os
import sys
import textwrap
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("GEMINI_API_KEY", "")
os.environ["OSV_ENABLED"] = "false"
os.environ["DATABASE_URL"] = "sqlite:///./test_codeatlas.db"

from app.services.scanner import SourceFile, detect_language, is_test_path  # noqa: E402


def make_file(path: str, content: str) -> SourceFile:
    content = textwrap.dedent(content)
    ext = Path(path).suffix.lower()
    return SourceFile(
        path=path, abs_path=path, size=len(content), language=detect_language(Path(path).name),
        extension=ext, is_binary=False, content=content, lines=content.count("\n") + 1,
        is_test=is_test_path(path),
    )


@pytest.fixture
def sample_repo(tmp_path: Path) -> Path:
    """Bilinen açıklar içeren küçük bir FastAPI + React deposu."""
    files = {
        "README.md": "# Demo\n\nKüçük bir demo API.\n",
        "backend/requirements.txt": "fastapi==0.100.0\nsqlalchemy>=2.0\nrequests==2.19.0\n",
        "backend/app/__init__.py": "",
        "backend/app/main.py": '''
            """Uygulamanın giriş noktası."""
            from fastapi import FastAPI
            from fastapi.middleware.cors import CORSMiddleware
            from app.api import users
            from app.core.config import settings

            app = FastAPI()
            app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True)
            app.include_router(users.router)
        ''',
        "backend/app/core/__init__.py": "",
        "backend/app/core/config.py": '''
            DATABASE_URL = "postgresql://admin:Sup3rS3cretPw@db.internal:5432/prod"
            DEBUG = True
        ''',
        "backend/app/api/__init__.py": "",
        "backend/app/api/users.py": '''
            from fastapi import APIRouter
            from ..services.user_service import get_user
            from app.models.user import User

            router = APIRouter(prefix="/users")

            @router.get("/{user_id}")
            def read_user(user_id: int):
                return get_user(user_id)
        ''',
        "backend/app/services/__init__.py": "",
        "backend/app/services/user_service.py": '''
            import sqlite3
            from app.models.user import User

            def get_user(user_id):
                conn = sqlite3.connect("x.db")
                return conn.execute(f"SELECT * FROM users WHERE id = {user_id}").fetchone()
        ''',
        "backend/app/models/__init__.py": "",
        "backend/app/models/user.py": "class User:\n    pass\n",
        "backend/tests/test_users.py": 'API_TOKEN = "ghp_' + "abcdefghijklmnopqrstuvwxyz0123456789" + '"\n',
        "frontend/package.json": '{"name":"web","scripts":{"dev":"next dev"},"dependencies":{"next":"14.0.0","react":"^18.2.0"}}',
        "frontend/tsconfig.json": "{}",
        "frontend/app/page.tsx": '''
            import { Card } from "@/components/Card";
            export default function Home() { return <Card html={location.hash} />; }
        ''',
        "frontend/app/layout.tsx": "export default function RootLayout({children}) { return children; }\n",
        "frontend/components/Card.tsx": '''
            export function Card({ html }: { html: string }) {
              return <div dangerouslySetInnerHTML={{ __html: html }} />;
            }
        ''',
        "examples/demo/requirements.txt": "flask==2.0.0\n",
        "examples/demo/app.py": "from flask import Flask\napp = Flask(__name__)\n\n@app.route('/hello')\ndef hello():\n    return 'hi'\n",
        "backend/tests/test_app.py": "from fastapi import FastAPI\napp = FastAPI()\n",
        ".env": "OPENAI_API_KEY=sk-proj-" + "A1b2C3d4E5f6G7h8I9j0" * 3 + "\n",
    }
    for rel, content in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(textwrap.dedent(content).lstrip("\n"), encoding="utf-8")
    return tmp_path
