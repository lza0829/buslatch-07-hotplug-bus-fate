import React, { useCallback, useEffect, useMemo, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

const 页大小 = 8;

export default function 拨出湾() {
  const [总线, set总线] = useState([]);
  const [外设, set外设] = useState([]);
  const [总线键, set总线键] = useState("板甲:SPI0");
  const [审计, set审计] = useState([]);
  const [廊, set廊] = useState([]);
  const [台, set台] = useState([]);
  const [err, setErr] = useState("");
  const [回包, set回包] = useState("");
  const [页, set页] = useState(0);

  const 刷新 = useCallback(() => {
    setErr("");
    Promise.all([取("/总线台"), 取("/拨出账"), 取("/会话廊"), 取("/外设册")])
      .then(([b, a, s, p]) => {
        set台(b);
        set总线(b);
        set审计(a);
        set廊(s);
        set外设(p);
      })
      .catch((e) => setErr(String(e.message || e)));
  }, []);

  useEffect(() => { 刷新(); }, [刷新]);

  const 本线审计 = useMemo(
    () => 审计.filter((r) => r.总线键 === 总线键),
    [审计, 总线键]
  );
  const 当前 = 台.find((b) => b.总线键 === 总线键);
  const 本线外设 = 外设.find((p) => p.总线键 === 总线键);
  const 新开会话数 = 廊.filter((s) => s.态 === "开" && s.总线键 === 总线键).length;
  const 总页 = Math.max(1, Math.ceil(本线审计.length / 页大小));
  const 安全页 = Math.min(页, 总页 - 1);
  const 本页 = 本线审计.slice(安全页 * 页大小, 安全页 * 页大小 + 页大小);

  const 做 = async (路径, body) => {
    setErr("");
    set回包("");
    try {
      const r = await 递(路径, body);
      set回包(JSON.stringify(r));
    } catch (e) {
      set回包(String(e.message || e));
    }
    刷新();
  };

  return (
    <div>
      <h1 className="题">拨出湾</h1>
      <p className="述">
        排线拔掉 → 打标写入拨出世代（灯与证据同票）→ 窗内开写回包「总线已拨出」→
        审计按键回翻非空 → 插回清灯清世代 → 再开拿新租约号。禁用钮只灰显，不产生任何拨出证据。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <select
          value={总线键}
          onChange={(e) => { set总线键(e.target.value); set页(0); }}
          style={{ background: "#0d1b26", color: "#d8e8ef", border: "1px solid #1c3342", padding: "0.45rem 0.6rem" }}
        >
          {总线.map((b) => <option key={b.总线键} value={b.总线键}>{b.总线键}（{b.协议}）</option>)}
        </select>
        <button
          className="主钮"
          onClick={() => 做("/总线/拨出", { 总线键, 缘由: "现场排线拔除" })}
        >
          排线拔除（拨出登记）
        </button>
        <button className="次" onClick={() => 做("/总线/插回", { 总线键 })}>插回排线</button>
        <button
          className="次"
          disabled={!本线外设}
          title={本线外设 ? `对外设「${本线外设.外设号}」开写` : "该总线无在册外设"}
          onClick={() => 做("/会话廊/开", { 外设号: 本线外设.外设号 })}
        >
          窗内开写探针（{本线外设 ? 本线外设.外设号 : "无外设"}）
        </button>
        <button className="次" onClick={刷新}>刷新</button>
        <button disabled title="禁用按钮冒充拨出不算证据，不写拨出账">
          禁用钮（冒充拨出无效）
        </button>
      </div>
      {回包 && <pre className="码">{回包}</pre>}

      {当前 && (
        <div className="格">
          <div className="格项 灯项">
            <b className={当前.拨出态 === "已拨出" ? "灯红" : "灯灰"}>
              {当前.拨出态 === "已拨出" ? "拨出灯亮" : "拨出灯灭"}
            </b>
            <span>拨出灯（独立灯位）</span>
          </div>
          <div className="格项 灯项">
            <b className={当前.占用态 === "占用" ? "灯黄" : "灯灰"}>
              {当前.占用态 === "占用" ? "占用灯亮" : "占用灯灭"}
            </b>
            <span>占用灯（独立灯位）</span>
          </div>
          <div className="格项"><b>{当前.拨出世代}</b><span>拨出世代戳</span></div>
          <div className="格项"><b>{新开会话数}</b><span>本线新开会话（开态）</span></div>
          <div className="格项"><b>{本线审计.filter((a) => a.态 === "拨出").length}</b><span>拨出证据笔数</span></div>
          <div className="格项"><b>{当前.拨出号 || "—"}</b><span>当前拨出号</span></div>
        </div>
      )}
      {当前 && (
        <p className="述">
          差异键 = 总线键 + 拨出世代 →{" "}
          <code>{当前.拨出世代 ? `${当前.总线键}#拨出世代${当前.拨出世代}` : "（无）"}</code>
          ；拨出时 {当前.拨出时 || "—"}
        </p>
      )}

      <h2 className="题" style={{ fontSize: "1.25rem" }}>拨出审计廊（按总线键倒序可翻）</h2>
      <Table
        rows={本页}
        cols={["记时", "态", "总线键", "拨出世代", "差异键", "拨出号", "证据", "缘由"]}
      />
      <div className="行" style={{ marginTop: "0.7rem" }}>
        <button className="次" disabled={安全页 === 0} onClick={() => set页(安全页 - 1)}>上一页</button>
        <span className="述" style={{ margin: 0 }}>第 {安全页 + 1} / {总页} 页 · 共 {本线审计.length} 笔</span>
        <button className="次" disabled={安全页 >= 总页 - 1} onClick={() => set页(安全页 + 1)}>下一页</button>
      </div>
    </div>
  );
}
