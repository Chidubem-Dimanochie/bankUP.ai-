export default function StatsCard({
  title,
  value,
  accent,
}: {
  title: string;
  value: string;
  accent?: boolean;
}) {
  return (
    <div
      style={{
        background: "#0f1821",
        border: "2px solid " + (accent ? "#2fbef2" : "#2a3b4c"),
        padding: 16,
        borderRadius: 10,
      }}
    >
      <div style={{ color: "#8fbad1" }}>{title}</div>
      <div style={{ fontSize: 28 }}>{value}</div>
    </div>
  );
}
