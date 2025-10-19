import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";

export default function Chart({
  data,
}: {
  data: { date: string; portfolioValue: number; marketValue: number }[];
}) {
  return (
    <div style={{ height: 300 }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart
          data={data.slice(-240)}
          margin={{ left: 12, right: 12, top: 8, bottom: 8 }}
        >
          <XAxis dataKey="date" hide />
          <YAxis />
          <Tooltip />
          <Legend />
          <Line
            type="monotone"
            dataKey="portfolioValue"
            name="Pool"
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="marketValue"
            name="Market"
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
