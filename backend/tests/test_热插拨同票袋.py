"""同票拨出臂 · 同票袋。

正例先拨再开应拒；插回后再开正例；拨出窗内拒开；同票登记与证据同笔；
禁用按钮冒充拨出无效；拨出差异键=总线键+拨出世代；拨出灯与占用灯分列；
拨出审计廊按总线键倒序可翻非空；非蓝徽字段；总线已拨出错码固定。
"""
from fastapi.testclient import TestClient

from app.main import app
from app.modules import 热插拨总线

总线键 = "板甲:SPI0"
外设 = "外设闪存"


def _复位(client) -> None:
    assert client.post("/演示/复位").status_code == 200


def test_先拨再开整拒_错码总线已拨出():
    with TestClient(app) as client:
        _复位(client)
        r = client.post("/总线/拨出", json={"总线键": 总线键})
        assert r.status_code == 200
        票 = r.json()
        assert 票["拨出态"] == 热插拨总线.拨出灯亮
        assert 票["差异键"] == f"{总线键}#拨出世代{票['拨出世代']}"
        # 窗内开写回包固定错码
        r2 = client.post("/会话廊/开", json={"外设号": 外设})
        assert r2.status_code == 409
        assert 热插拨总线.已拨出错码 in r2.text
        # 幽灵不可开：新开会话计数不增（仅失败闭，无“开”态行）
        廊 = client.get("/会话廊").json()
        assert all(s["态"] != "开" for s in 廊)
        assert all(s["租约号"] == "" for s in 廊)
        租 = client.get("/租约簿").json()
        assert all(t["态"] != "有效" for t in 租)
        # 冲突行钉拨出证据
        冲突 = client.get("/冲突账").json()
        行 = next(x for x in 冲突 if x["错码"] == 热插拨总线.已拨出错码)
        assert 行["拨出号"] == 票["拨出号"]


def test_拨出审计非空_按总线键倒序可翻():
    with TestClient(app) as client:
        _复位(client)
        client.post("/总线/拨出", json={"总线键": 总线键})
        client.post("/总线/插回", json={"总线键": 总线键})
        client.post("/总线/拨出", json={"总线键": 总线键, "缘由": "二次拔除"})
        审计 = client.get("/拨出账", params={"总线键": 总线键}).json()
        assert len(审计) == 3
        # 时间倒序：末翻到的最新一笔在最前
        记时 = [a["记时"] for a in 审计]
        assert 记时 == sorted(记时, reverse=True)
        assert 审计[0]["态"] == "拨出"
        assert 审计[-1]["态"] == "拨出"
        # 只翻本总线键
        他线 = client.get("/拨出账", params={"总线键": "板甲:I2C1"}).json()
        assert 他线 == []
        全 = client.get("/拨出账").json()
        assert len(全) == 3


def test_重复拨出拒绝_世代戳不跳号():
    with TestClient(app) as client:
        _复位(client)
        票1 = client.post("/总线/拨出", json={"总线键": 总线键}).json()
        r = client.post("/总线/拨出", json={"总线键": 总线键})
        assert r.status_code == 409
        assert 热插拨总线.已拨出错码 in r.text
        审计 = client.get("/拨出账", params={"总线键": 总线键}).json()
        assert len(审计) == 1
        assert 审计[0]["拨出世代"] == 票1["拨出世代"] == 1


def test_占用中拨出_双灯分列_再开仍拒():
    with TestClient(app) as client:
        _复位(client)
        开 = client.post("/会话廊/开", json={"外设号": 外设}).json()
        client.post("/总线/拨出", json={"总线键": 总线键})
        台 = {b["总线键"]: b for b in client.get("/总线台").json()}[总线键]
        # 拨出灯与占用灯分列：两个独立字段同时成立
        assert 台["拨出态"] == 热插拨总线.拨出灯亮
        assert 台["占用态"] == "占用"
        assert 台["持有租约"] == 开["租约号"]
        assert 台["拨出号"]
        r = client.post("/会话廊/开", json={"外设号": 外设})
        assert r.status_code == 409
        assert 热插拨总线.已拨出错码 in r.text
        # 原开会话仍可关，关后占用灯灭而拨出灯仍红
        assert client.post("/会话廊/关", json={"会话号": 开["会话号"]}).status_code == 200
        台 = {b["总线键"]: b for b in client.get("/总线台").json()}[总线键]
        assert 台["占用态"] == "空闲"
        assert 台["拨出态"] == 热插拨总线.拨出灯亮


def test_核证核对位与已拨出错码同屏():
    with TestClient(app) as client:
        _复位(client)
        client.post("/总线/拨出", json={"总线键": 总线键})
        client.post("/会话廊/开", json={"外设号": 外设})
        v = client.get("/总线验").json()
        assert v["核对位"] is True
        assert v["拨出总线数"] == 1
        assert v["拨出审计数"] >= 1
        冲突 = client.get("/冲突账").json()
        assert any(x["错码"] == 热插拨总线.已拨出错码 for x in 冲突)


def test_禁用按钮冒充拨出无效_假亮核证红():
    with TestClient(app) as client:
        _复位(client)
        # 禁用按钮只把灯拨红，不写拨出账：禁止冒充证据
        from app.db import 连接
        c = 连接()
        try:
            c.execute(
                "UPDATE 总线台 SET 拨出态=? WHERE 总线键=?",
                (热插拨总线.拨出灯亮, 总线键),
            )
            c.commit()
        finally:
            c.close()
        v = client.get("/总线验").json()
        assert v["核对位"] is False
        assert any("假亮" in p or "缺世代戳" in p for p in v["问题"])
        # 无证据的假亮仍不得放行开写（开写闸查账失败同样整拒）
        r = client.post("/会话廊/开", json={"外设号": 外设})
        assert r.status_code == 409
        assert 热插拨总线.已拨出错码 in r.text


def test_插回清灯清世代_再开拿新租约号():
    with TestClient(app) as client:
        _复位(client)
        首 = client.post("/会话廊/开", json={"外设号": 外设}).json()
        client.post("/会话廊/关", json={"会话号": 首["会话号"]})
        client.post("/总线/拨出", json={"总线键": 总线键})
        client.post("/总线/插回", json={"总线键": 总线键})
        台 = {b["总线键"]: b for b in client.get("/总线台").json()}[总线键]
        assert 台["拨出态"] == 热插拨总线.拨出灯灭
        assert 台["拨出世代"] == 0
        assert 台["拨出号"] == ""
        assert 台["拨出时"] == ""
        再 = client.post("/会话廊/开", json={"外设号": 外设})
        assert 再.status_code == 200
        新 = 再.json()
        assert 新["租约号"] != 首["租约号"]
        assert 新["会话号"] != 首["会话号"]
        assert client.get("/总线验").json()["核对位"] is True


def test_未拨出插回应拒():
    with TestClient(app) as client:
        _复位(client)
        r = client.post("/总线/插回", json={"总线键": 总线键})
        assert r.status_code == 409


def test_非蓝徽字段_与冻结台字段分列():
    with TestClient(app) as client:
        _复位(client)
        台 = {b["总线键"]: b for b in client.get("/总线台").json()}[总线键]
        # 冻结台蓝徽字段与拨出灯各自独立，电缆故事线禁止借用
        assert "冻结" in 台
        assert "拨出态" in 台 and "拨出世代" in 台 and "拨出号" in 台
        assert 台["冻结"] == "否"
        assert 台["拨出态"] == 热插拨总线.拨出灯灭
