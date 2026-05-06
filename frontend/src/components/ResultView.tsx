import ChartCard from "./ChartCard";
import DataTable from "./DataTable";
import SqlBlock from "./SqlBlock";
import type { QueryResult } from "../types";

interface Props {
  result: QueryResult;
}

export default function ResultView({ result }: Props) {
  if (!result.success) return null;

  return (
    <div>
      {result.sql && <SqlBlock sql={result.sql} />}
      {result.chart?.plotly_json && <ChartCard plotlyJson={result.chart.plotly_json} />}
      {result.data && result.data.columns.length > 0 && (
        <DataTable columns={result.data.columns} rows={result.data.rows} />
      )}
      {result.explanation && (
        <div style={{ color: "#666", lineHeight: 1.6, whiteSpace: "pre-wrap" }}>
          {result.explanation}
        </div>
      )}
    </div>
  );
}
