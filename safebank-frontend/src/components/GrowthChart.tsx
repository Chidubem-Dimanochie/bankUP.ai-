import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
export default function GrowthChart({
  data,
}: {
  data: { date: string; portfolioValue: number; marketValue: number }[];
}) {
  return (
    <div style={{ height: 320 }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart
          data={data.slice(-240)}
          margin={{ left: 8, right: 8, top: 8, bottom: 8 }}
        >
          <XAxis dataKey="date" hide />
          <YAxis />
          <Tooltip />
          <Legend />
          <Line
            type="monotone"
            dataKey="portfolioValue"
            name="AI Portfolio"
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="marketValue"
            name="S&P 500"
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
