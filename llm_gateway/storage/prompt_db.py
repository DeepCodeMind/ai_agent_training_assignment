import aiosqlite
from pathlib import Path
from typing import Optional

from schemas.prompt import PromptTemplate, PromptTemplateCreate

DB_PATH = Path(__file__).parent.parent / "data" / "prompts.db"


class PromptStorage:
    """SQLite 提示词模板存储，单表版本化"""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path

    async def init_db(self):
        """初始化数据库表"""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS prompt_templates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    template TEXT NOT NULL,
                    variables TEXT NOT NULL,  -- JSON array
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(name, version)
                )
            """)
            await db.commit()

    async def create_version(
        self, create: PromptTemplateCreate
    ) -> PromptTemplate:
        """创建新版本，版本号自动递增"""
        async with aiosqlite.connect(self.db_path) as db:
            # 找当前最新版本
            async with db.execute(
                "SELECT MAX(version) FROM prompt_templates WHERE name = ?",
                (create.name,)
            ) as cursor:
                row = await cursor.fetchone()
                next_version = 1 if row[0] is None else row[0] + 1

            import json
            variables_json = json.dumps(create.variables)

            cursor = await db.execute(
                """
                INSERT INTO prompt_templates (name, version, template, variables)
                VALUES (?, ?, ?, ?)
                """,
                (create.name, next_version, create.template, variables_json)
            )
            await db.commit()

            last_id = cursor.lastrowid
            return await self._row_to_template(
                (last_id, create.name, next_version, create.template, variables_json, None)
            )

    async def get_latest(self, name: str) -> Optional[PromptTemplate]:
        """获取最新版本"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT * FROM prompt_templates
                WHERE name = ?
                ORDER BY version DESC
                LIMIT 1
                """,
                (name,)
            ) as cursor:
                row = await cursor.fetchone()
                if not row:
                    return None
                return await self._row_to_template(tuple(row))

    async def get_by_version(self, name: str, version: int) -> Optional[PromptTemplate]:
        """获取指定版本"""
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                """
                SELECT * FROM prompt_templates
                WHERE name = ? AND version = ?
                """,
                (name, version)
            ) as cursor:
                row = await cursor.fetchone()
                if not row:
                    return None
                return await self._row_to_template(tuple(row))

    async def list_versions(self, name: str) -> list[int]:
        """列出所有版本号"""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT version FROM prompt_templates WHERE name = ? ORDER BY version",
                (name,)
            ) as cursor:
                rows = await cursor.fetchall()
                return [row[0] for row in rows]

    async def list_templates(self) -> list[str]:
        """列出所有模板名称"""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT DISTINCT name FROM prompt_templates ORDER BY name"
            ) as cursor:
                rows = await cursor.fetchall()
                return [row[0] for row in rows]

    async def delete_template(self, name: str) -> bool:
        """删除所有版本"""
        async with aiosqlite.connect(self.db_path) as db:
            result = await db.execute("DELETE FROM prompt_templates WHERE name = ?", (name,))
            await db.commit()
            return result.rowcount > 0

    async def _row_to_template(self, row: tuple) -> PromptTemplate:
        import json
        id_, name, version, template, variables_json, created_at = row
        variables = json.loads(variables_json) if variables_json else []
        created_at_str = created_at if created_at else ""
        return PromptTemplate(
            id=id_,
            name=name,
            version=version,
            template=template,
            variables=variables,
            created_at=created_at_str,
        )
