type U = {
  id: number;
  name: string;
  safeValue: number;
  gainPct: number;
  totalDeposited: number;
};
export default function Leaderboard({ users }: { users: U[] }) {
  const sorted = [...(users || [])].sort(
    (a, b) => (b.gainPct || 0) - (a.gainPct || 0)
  );
  return (
    <table style={{ width: "100%", borderCollapse: "collapse" }}>
      <thead>
        <tr>
          <th align="left">Rank</th>
          <th align="left">Name</th>
          <th align="right">Gain %</th>
          <th>Action</th>
        </tr>
      </thead>
      <tbody>
        {sorted.length === 0 && (
          <tr>
            <td colSpan={4} style={{ padding: 12, color: "#90a4ae" }}>
              No investors yet.
            </td>
          </tr>
        )}
        {sorted.map((u, i) => (
          <tr key={u.id}>
            <td>{i + 1}</td>
            <td>{u.name}</td>
            <td align="right">{(u.gainPct || 0).toFixed(2)}%</td>
            <td>
              <a href={`/portfolio`}>Open</a>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
