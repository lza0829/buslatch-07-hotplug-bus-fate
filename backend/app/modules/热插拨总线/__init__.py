"""热插拨总线（同票拨出臂）。

唯一贯彻的架构：拨出登记与拨出证据同笔事务落账（同票）。
- 排线拔除 -> 打标写入拨出世代（总线台灯态 + 拨出账证据同一票提交）
- 拨出窗内任何开写 -> 核回拨出证据 -> 失败闭（败方会话 + 冲突账同票），错码「总线已拨出」
- 插回 -> 清拨出灯、清拨出世代，留插回审计；再开须发新租约号
- 禁用按钮式亮灯不写拨出账，核证必判假亮；禁止借用冻结台蓝徽字段

另一条「缺口拨出臂」不作为生产路径，仅由 tests/test_热插拨缺口袋.py
以抽证故障注入的方式验证：抽掉拨出证据后再开依旧整拒、可开灯假亮会被核证钉红。
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

# 错码总线已拨出：窗内开写回包固定文案
已拨出错码 = "总线已拨出"

# 灯态分列：拨出灯与占用灯是两个独立字段，互不吞并
拨出灯亮 = "已拨出"
拨出灯灭 = "空闲"


class 拨出异常(Exception):
    """拨出域异常，文案即对外错码。"""


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 新号(前缀: str) -> str:
    return f"{前缀}-{uuid.uuid4().hex[:10]}"


def 初始化(c) -> None:
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 拨出账 (
  拨出号 TEXT PRIMARY KEY,
  总线键 TEXT NOT NULL,
  拨出世代 INTEGER NOT NULL,
  差异键 TEXT NOT NULL,
  态 TEXT NOT NULL,
  证据 TEXT NOT NULL,
  缘由 TEXT NOT NULL DEFAULT '',
  记时 TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_拨出账_总线_倒序
  ON 拨出账(总线键, 记时 DESC, 拨出世代 DESC);
"""
    )
    # 既有库迁移：总线台加拨出灯列；冲突账加拨出证据回指针
    既有列 = {r[1] for r in c.execute("PRAGMA table_info(总线台)").fetchall()}
    for 列, 声明 in (
        ("拨出态", "TEXT NOT NULL DEFAULT '空闲'"),
        ("拨出世代", "INTEGER NOT NULL DEFAULT 0"),
        ("拨出号", "TEXT NOT NULL DEFAULT ''"),
        ("拨出时", "TEXT NOT NULL DEFAULT ''"),
    ):
        if 列 not in 既有列:
            c.execute(f"ALTER TABLE 总线台 ADD COLUMN {列} {声明}")
    冲突列 = {r[1] for r in c.execute("PRAGMA table_info(冲突账)").fetchall()}
    if "拨出号" not in 冲突列:
        c.execute("ALTER TABLE 冲突账 ADD COLUMN 拨出号 TEXT NOT NULL DEFAULT ''")


def _总线(c, 总线键: str):
    return c.execute("SELECT * FROM 总线台 WHERE 总线键=?", (总线键,)).fetchone()


def 拨出(c, 总线键: str, 缘由: str = "现场排线拔除") -> dict:
    """同票拨出：灯态打标与拨出账证据在同一笔事务，失败整体回滚。"""
    c.execute("BEGIN IMMEDIATE")
    try:
        bus = _总线(c, 总线键)
        if not bus:
            raise 拨出异常("总线不存在")
        if bus["拨出态"] == 拨出灯亮:
            # 已在拨出窗内：拒绝重复登记，世代戳不得跳号
            raise 拨出异常(已拨出错码)
        ts = 现在()
        世代 = (
            c.execute(
                "SELECT COALESCE(MAX(拨出世代), 0) + 1 FROM 拨出账 WHERE 总线键=?",
                (总线键,),
            ).fetchone()[0]
        )
        拨出号 = 新号("拨出")
        差异键 = f"{总线键}#拨出世代{世代}"
        证据 = f"排线拔除打标:{差异键}@{ts}"
        # 灯态与证据同票：任一笔失败整体回到拨出前
        c.execute(
            "UPDATE 总线台 SET 拨出态=?, 拨出世代=?, 拨出号=?, 拨出时=?, 更新时=? "
            "WHERE 总线键=?",
            (拨出灯亮, 世代, 拨出号, ts, ts, 总线键),
        )
        c.execute(
            "INSERT INTO 拨出账(拨出号,总线键,拨出世代,差异键,态,证据,缘由,记时) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (拨出号, 总线键, 世代, 差异键, "拨出", 证据, 缘由 or "", ts),
        )
        c.commit()
    except Exception:
        c.rollback()
        raise
    return {
        "拨出号": 拨出号,
        "总线键": 总线键,
        "拨出世代": 世代,
        "差异键": 差异键,
        "拨出态": 拨出灯亮,
        "占用态": bus["占用态"],
        "记时": ts,
    }


def 插回(c, 总线键: str) -> dict:
    """插回排线：清拨出灯、清拨出世代，插回笔留审计。"""
    c.execute("BEGIN IMMEDIATE")
    try:
        bus = _总线(c, 总线键)
        if not bus:
            raise 拨出异常("总线不存在")
        if bus["拨出态"] != 拨出灯亮:
            raise 拨出异常("总线未拨出")
        ts = 现在()
        世代 = bus["拨出世代"]
        拨出号 = 新号("插回")
        差异键 = f"{总线键}#拨出世代{世代}"
        c.execute(
            "UPDATE 总线台 SET 拨出态=?, 拨出世代=?, 拨出号=?, 拨出时=?, 更新时=? "
            "WHERE 总线键=?",
            (拨出灯灭, 0, "", "", ts, 总线键),
        )
        c.execute(
            "INSERT INTO 拨出账(拨出号,总线键,拨出世代,差异键,态,证据,缘由,记时) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (拨出号, 总线键, 世代, 差异键, "插回", f"插回清灯清世代:{差异键}@{ts}", "", ts),
        )
        c.commit()
    except Exception:
        c.rollback()
        raise
    return {
        "插回号": 拨出号,
        "总线键": 总线键,
        "拨出态": 拨出灯灭,
        "占用态": bus["占用态"],
        "记时": ts,
    }


def 审计列(c, 总线键: str = "") -> list[dict]:
    """拨出审计廊：按总线键过滤，时间倒序可翻。"""
    if 总线键:
        rows = c.execute(
            "SELECT * FROM 拨出账 WHERE 总线键=? ORDER BY 记时 DESC, rowid DESC",
            (总线键,),
        ).fetchall()
    else:
        rows = c.execute(
            "SELECT * FROM 拨出账 ORDER BY 记时 DESC, rowid DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def 开写闸(c, 外设行, 总线行, 会话号: str, ts: str) -> None:
    """开写同票裁决：拨出窗外放行；窗内整拒并失败闭落账。

    由 总线外设闩.开会话 在其开写事务内调用，本函数不自行提交。
    """
    if 总线行["拨出态"] != 拨出灯亮:
        return
    拨出号 = 总线行["拨出号"]
    证 = c.execute(
        "SELECT 拨出号, 拨出世代 FROM 拨出账 WHERE 拨出号=? AND 态='拨出'",
        (拨出号,),
    ).fetchone()
    if not 证:
        # 抽证情形：灯仍红即整拒，缺口交给核证钉红，绝不可放行
        世代 = 总线行["拨出世代"]
    else:
        世代 = 证["拨出世代"]
    # 失败闭：败方会话与冲突行同票落账，冲突行回指拨出证据
    c.execute(
        "INSERT INTO 会话廊(会话号,外设号,总线键,租约号,态,幂等键,开时,关时) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (会话号, 外设行["外设号"], 总线行["总线键"], "", "关", "", ts, ts),
    )
    c.execute(
        "INSERT INTO 冲突账(冲突号,总线键,败方会话,胜出租约,错码,记时,拨出号) "
        "VALUES(?,?,?,?,?,?,?)",
        (
            新号("冲突"),
            总线行["总线键"],
            会话号,
            "",
            已拨出错码,
            ts,
            拨出号,
        ),
    )
    raise 拨出异常(已拨出错码)


def 核验(c) -> tuple[list[str], dict]:
    """拨出域核证：灯、世代戳、证据三方对账；返回问题与计数。"""
    问题: list[str] = []
    总线行 = c.execute("SELECT * FROM 总线台").fetchall()
    for b in 总线行:
        if b["拨出态"] == 拨出灯亮:
            if not b["拨出世代"] or not b["拨出号"]:
                问题.append(f"总线{b['总线键']}拨出灯亮但缺世代戳或拨出号")
                continue
            证 = c.execute(
                "SELECT * FROM 拨出账 WHERE 拨出号=? AND 态='拨出'",
                (b["拨出号"],),
            ).fetchone()
            if not 证:
                问题.append(f"总线{b['总线键']}拨出灯亮但拨出账无证据（假亮）")
            末笔 = c.execute(
                "SELECT 态 FROM 拨出账 WHERE 总线键=? ORDER BY 记时 DESC, rowid DESC LIMIT 1",
                (b["总线键"],),
            ).fetchone()
            if not 末笔 or 末笔["态"] != "拨出":
                问题.append(f"总线{b['总线键']}拨出灯与审计末笔不符")
        else:
            if b["拨出世代"] or b["拨出号"] or b["拨出时"]:
                问题.append(f"总线{b['总线键']}拨出灯灭却残留世代戳")
    # 冲突账里的拨出错码必须能核回拨出证据
    for r in c.execute(
        "SELECT * FROM 冲突账 WHERE 错码=?", (已拨出错码,)
    ).fetchall():
        if not r["拨出号"]:
            问题.append(f"冲突{r['冲突号']}拨出拒开未挂拨出证据号")
            continue
        证 = c.execute(
            "SELECT 拨出号 FROM 拨出账 WHERE 拨出号=? AND 态='拨出'",
            (r["拨出号"],),
        ).fetchone()
        if not 证:
            问题.append(f"冲突{r['冲突号']}回指拨出证据{r['拨出号']}已缺失")
    计数 = {
        "拨出总线数": sum(1 for b in 总线行 if b["拨出态"] == 拨出灯亮),
        "拨出审计数": c.execute("SELECT COUNT(*) FROM 拨出账").fetchone()[0],
    }
    return 问题, 计数
