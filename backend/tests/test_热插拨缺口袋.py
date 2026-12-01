"""缺口拨出臂 · 拨出缺口袋（故障注入分册）。

生产只贯彻同票拨出臂；本册不新增第二条路径，而是人工抽掉拨出证据，
验证抽证后再开依旧整拒、可开灯假亮会被核证钉红，两条观测切开断言。
另含：半截拨出登记回滚、拨出与开写同窗交错失败闭。
"""
import threading

import pytest
from fastapi.testclient import TestClient

from app.db import 连接
from app.main import app
from app.modules import 热插拨总线

总线键 = "板甲:SPI0"
外设 = "外设闪存"


def _复位(client) -> None:
    assert client.post("/演示/复位").status_code == 200


def _抽证(总线键: str) -> None:
    """故障注入：抽掉拨出账里的拨出证据，灯态保留（制造缺口）。"""
    c = 连接()
    try:
        c.execute("DELETE FROM 拨出账 WHERE 总线键=? AND 态='拨出'", (总线键,))
        c.commit()
    finally:
        c.close()


def test_抽证后再开_新会话不落_可开灯假亮红():
    with TestClient(app) as client:
        _复位(client)
        票 = client.post("/总线/拨出", json={"总线键": 总线键}).json()
        _抽证(总线键)
        # 观测一：抽证后再开——新会话不会落成（失败闭，无有效租约）
        r = client.post("/会话廊/开", json={"外设号": 外设})
        assert r.status_code == 409
        assert 热插拨总线.已拨出错码 in r.text
        廊 = client.get("/会话廊").json()
        assert all(s["态"] != "开" for s in 廊)
        assert all(s["租约号"] == "" for s in 廊)
        assert all(t["态"] != "有效" for t in client.get("/租约簿").json())
        # 观测二：拨出灯仍亮但证据已缺——可开灯假亮，核证钉红
        台 = {b["总线键"]: b for b in client.get("/总线台").json()}[总线键]
        assert 台["拨出态"] == 热插拨总线.拨出灯亮
        v = client.get("/总线验").json()
        assert v["核对位"] is False
        assert any("假亮" in p for p in v["问题"])
        # 冲突行回指的证据缺失也被同屏钉出
        assert any(票["拨出号"] in p for p in v["问题"])


def test_抽证后插回收口_再开正例拿新号():
    with TestClient(app) as client:
        _复位(client)
        首 = client.post("/会话廊/开", json={"外设号": 外设}).json()
        client.post("/会话廊/关", json={"会话号": 首["会话号"]})
        client.post("/总线/拨出", json={"总线键": 总线键})
        _抽证(总线键)
        # 插回仍须清灯清世代（缺口也能收口，不允许带病维持可开绿）
        assert client.post("/总线/插回", json={"总线键": 总线键}).status_code == 200
        台 = {b["总线键"]: b for b in client.get("/总线台").json()}[总线键]
        assert 台["拨出态"] == 热插拨总线.拨出灯灭
        assert 台["拨出世代"] == 0 and 台["拨出号"] == ""
        r = client.post("/会话廊/开", json={"外设号": 外设})
        assert r.status_code == 200
        新 = r.json()
        assert 新["租约号"] != 首["租约号"]
        assert client.get("/总线验").json()["核对位"] is True


def test_半截拨出登记回滚_回到拨出前空闲():
    """半截拨出戳：证据笔提交前炸掉，灯态必须一起回到拨出前。"""
    with TestClient(app) as client:
        _复位(client)

        class 炸连接:
            """代理真连接，仅在拨出账证据笔上引爆，其余透传。"""

            def __init__(self, 真):
                object.__setattr__(self, "_真", 真)

            def execute(self, 语句, 参数=()):
                if "INSERT INTO 拨出账" in 语句:
                    raise RuntimeError("半截拨出：证据笔故障")
                return self._真.execute(语句, 参数)

            def __getattr__(self, 名):
                return getattr(self._真, 名)

        c = 炸连接(连接())
        with pytest.raises(RuntimeError):
            热插拨总线.拨出(c, 总线键)
        c.close()
        c = 连接()
        try:
            台 = c.execute(
                "SELECT * FROM 总线台 WHERE 总线键=?", (总线键,)
            ).fetchone()
            assert 台["拨出态"] == 热插拨总线.拨出灯灭
            assert 台["拨出世代"] == 0 and 台["拨出号"] == ""
            assert c.execute("SELECT COUNT(*) FROM 拨出账").fetchone()[0] == 0
        finally:
            c.close()
        # 回到拨出前：开写正常
        r = client.post("/会话廊/开", json={"外设号": 外设})
        assert r.status_code == 200


def test_拨出与开写同窗交错_只能失败闭():
    """拨出瞬间与占线提交交错：写锁串行化，要么先占后拨（再开拒），
    要么先拨后占（开写直接拒），绝不允许拨出后无证据亮占线成功。"""
    with TestClient(app) as client:
        _复位(client)
        闸门 = threading.Event()
        结果 = {}

        def 拨线():
            c = 连接()
            try:
                c.execute("BEGIN IMMEDIATE")
                闸门.set()
                # 持锁等开写来撞，再同票完成拨出
                threading.Event().wait(0.25)
                bus = c.execute(
                    "SELECT * FROM 总线台 WHERE 总线键=?", (总线键,)
                ).fetchone()
                ts = 热插拨总线.现在()
                世代 = 1
                号 = 热插拨总线.新号("拨出")
                差异 = f"{总线键}#拨出世代{世代}"
                c.execute(
                    "UPDATE 总线台 SET 拨出态=?,拨出世代=?,拨出号=?,拨出时=?,更新时=? "
                    "WHERE 总线键=?",
                    (热插拨总线.拨出灯亮, 世代, 号, ts, ts, 总线键),
                )
                c.execute(
                    "INSERT INTO 拨出账(拨出号,总线键,拨出世代,差异键,态,证据,缘由,记时) "
                    "VALUES(?,?,?,?,?,?,?,?)",
                    (号, 总线键, 世代, 差异, "拨出", f"交错:{差异}@{ts}", "", ts),
                )
                c.commit()
                结果["拨出"] = 号
            except Exception as e:  # pragma: no cover - 兜底记录
                结果["拨出错"] = repr(e)
                c.rollback()
            finally:
                c.close()

        t = threading.Thread(target=拨线)
        t.start()
        闸门.wait(2)
        r = client.post("/会话廊/开", json={"外设号": 外设})
        t.join(5)
        assert "拨出错" not in 结果
        # 开写撞上拨出写锁：要么锁等待后被拨出闸拒，要么先占成功后被拨出
        台 = {b["总线键"]: b for b in client.get("/总线台").json()}[总线键]
        if r.status_code == 200:
            # 先占后拨：占线成功有证，拨出灯随后亮；此刻再开必拒
            assert 台["占用态"] == "占用" and 台["持有租约"]
            assert 台["拨出态"] == 热插拨总线.拨出灯亮
            r2 = client.post("/会话廊/开", json={"外设号": 外设})
            assert r2.status_code == 409
            assert 热插拨总线.已拨出错码 in r2.text
        else:
            assert r.status_code == 409
            assert 热插拨总线.已拨出错码 in r.text
        # 无论哪种顺序，核证必须干净：无假亮、无无证占线
        assert client.get("/总线验").json()["核对位"] is True
