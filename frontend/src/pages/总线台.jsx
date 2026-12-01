import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";

const 列 = ["总线键", "板号", "总线名", "协议", "占用灯", "拨出灯", "拨出世代", "持有租约", "拨出号", "冻结", "更新时"];

function 灯({ 态, 亮类, 亮文, 灭文 }) {
  const 亮 = 态 === 亮文;
  return (
    <span className={`灯 ${亮 ? 亮类 : "灯灰"}`}>
      <i className="灯珠" aria-hidden="true" />
      {亮 ? 亮文 : 灭文}
    </span>
  );
}

export default function 总线台() {
  const [rows, setRows] = useState([]);
  const reload = () => 取("/总线台").then(setRows);
  useEffect(() => { reload(); }, []);
  return (
    <div>
      <h1 className="题">总线台</h1>
      <p className="述">
        每条总线的协议、占用灯与拨出灯分列两个独立灯位。占用绿必须能对上有效租约；
        拨出灯红必须能核回拨出账证据，禁用钮式假亮会在总线验钉红。冻结蓝徽是另一字段，互不借用。
      </p>
      <div className="行"><button className="次" onClick={reload}>刷新</button></div>
      {!rows.length ? <p className="空">暂无行</p> : (
        <div className="表壳">
          <table className="表">
            <thead>
              <tr>{列.map((k) => <th key={k}>{k}</th>)}</tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.总线键}>
                  <td>{r.总线键}</td>
                  <td>{r.板号}</td>
                  <td>{r.总线名}</td>
                  <td>{r.协议}</td>
                  <td><灯 态={r.占用态} 亮类="灯黄" 亮文="占用" 灭文="空闲" /></td>
                  <td><灯 态={r.拨出态} 亮类="灯红" 亮文="已拨出" 灭文="空闲" /></td>
                  <td>{r.拨出世代}</td>
                  <td>{r.持有租约 || "—"}</td>
                  <td>{r.拨出号 || "—"}</td>
                  <td><span className={r.冻结 === "是" ? "徽蓝" : "徽灰"}>{r.冻结 === "是" ? "冻结蓝徽" : "未冻结"}</span></td>
                  <td>{r.更新时}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
