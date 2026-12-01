import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";

const 列 = ["会话号", "外设号", "总线键", "租约号", "态", "判", "幂等键", "开时", "关时"];

export default function 会话廊() {
  const [rows, setRows] = useState([]);
  const [外设号, set外设号] = useState("外设闪存");
  const [err, setErr] = useState("");
  const reload = () => 取("/会话廊").then(setRows);
  useEffect(() => { reload(); }, []);
  const 开 = () => {
    setErr("");
    递("/会话廊/开", { 外设号 })
      .then(reload)
      .catch((e) => { setErr(String(e.message || e)); reload(); });
  };
  const 关 = (会话号) => {
    setErr("");
    递("/会话廊/关", { 会话号 }).then(reload).catch((e) => setErr(String(e.message || e)));
  };
  return (
    <div>
      <h1 className="题">会话廊</h1>
      <p className="述">
        开会话占租约；同总线第二开应失败并记冲突。拨出窗内开写整拒：回包错码「总线已拨出」，
        廊内只落一条关态、无租约号的失败闭行，绝不出现幽灵可开。关闭须同票释租。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <input value={外设号} onChange={(e) => set外设号(e.target.value)} style={{ background: "#0d1b26", color: "#d8e8ef", border: "1px solid #1c3342", padding: "0.45rem 0.6rem" }} />
        <button className="主钮" onClick={开}>开会话</button>
        <button className="次" onClick={reload}>刷新</button>
      </div>
      {!rows.length ? <p className="空">暂无行</p> : (
        <div className="表壳">
          <table className="表">
            <thead>
              <tr>{列.map((k) => <th key={k}>{k}</th>)}</tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const 失败闭 = r.态 === "关" && !r.租约号 && !!r.开时;
                return (
                  <tr key={r.会话号}>
                    <td>{r.会话号}</td>
                    <td>{r.外设号}</td>
                    <td>{r.总线键}</td>
                    <td>{r.租约号 || "—"}</td>
                    <td>
                      <span className={r.态 === "开" ? "通" : "断"}>{r.态}</span>
                    </td>
                    <td>{失败闭 ? <span className="徽闭">失败闭·无租约</span> : "—"}</td>
                    <td>{r.幂等键 || "—"}</td>
                    <td>{r.开时 || "—"}</td>
                    <td>{r.关时 || "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <div className="行" style={{ marginTop: "0.8rem" }}>
        {rows.filter((r) => r.态 === "开").map((r) => (
          <button key={r.会话号} className="次" onClick={() => 关(r.会话号)}>关闭 {r.会话号}</button>
        ))}
      </div>
    </div>
  );
}
