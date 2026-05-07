import { memo, useEffect, useRef } from "react";
import Plotly from "plotly.js-dist-min";

interface Props {
  plotlyJson: Record<string, unknown>;
}

function ChartCard({ plotlyJson }: Props) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) {
      console.warn("[ChartCard] div ref is null, skipping render");
      return;
    }
    try {
      const data = (plotlyJson?.data as any[]) || [];
      const layout = (plotlyJson?.layout as any) || {};
      console.log("[ChartCard] rendering", { dataLen: data.length });
      Plotly.newPlot(el, data, { ...layout, autosize: true }, {
        responsive: true,
        displaylogo: false,
      });
    } catch (e) {
      console.error("[ChartCard] render error:", e);
    }
    return () => {
      try { Plotly.purge(el); } catch {}
    };
  }, [plotlyJson]);

  return (
    <div
      ref={ref}
      style={{ width: "100%", height: 400, marginBottom: 8 }}
    />
  );
}

export default memo(ChartCard);
