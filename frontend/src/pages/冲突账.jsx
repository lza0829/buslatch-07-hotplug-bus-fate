import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

export default function 冲突账() {
  const [rows, setRows] = useState([]);
  useEffect(() => { 取("/冲突账").then(setRows); }, []);
  return (
    <div>
      <h1 className="题">冲突账</h1>
      <p className="述">争线失败闭落账。败方会话与胜出租约可回翻；错码「总线已拨出」行的拨出号须核回拨出账证据。</p>
      <Table rows={rows} cols={["记时", "冲突号", "总线键", "败方会话", "胜出租约", "错码", "拨出号"]} />
    </div>
  );
}
