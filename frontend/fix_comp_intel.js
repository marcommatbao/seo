const fs = require('fs');
let code = fs.readFileSync('src/app/competitive-intel/page.tsx', 'utf8');

// 1. remove WS_ID
code = code.replace(/const\s+WS_ID\s*=\s*1;\s*(?:\/\/.*)?\n/, '');

// 2. replace WS_ID with workspaceId
code = code.replaceAll('WS_ID', 'workspaceId');

// 3. add props
code = code.replace('function RadarTab() {', 'function RadarTab({ workspaceId }: { workspaceId: number }) {');
code = code.replace('function SOVTab() {', 'function SOVTab({ workspaceId }: { workspaceId: number }) {');
code = code.replace('function TrendsTab() {', 'function TrendsTab({ workspaceId }: { workspaceId: number }) {');
code = code.replace('function GapsTab() {', 'function GapsTab({ workspaceId }: { workspaceId: number }) {');

// 4. fix callback deps
code = code.replaceAll('}, []);', '}, [workspaceId]);');

// 5. replace CompetitiveIntelPage
const page_code = `export default function CompetitiveIntelPage() {
  const [activeTab, setActiveTab] = useState<Tab>("radar");
  const [workspaceIdState, setWorkspaceIdState] = useState(1);
  const [workspaces, setWorkspaces] = useState<any[]>([]);

  useEffect(() => {
    fetch(\`\$\{API\}/api/v1/workspaces/\`)
      .then(r => r.json())
      .then(d => {
        const ws = d.workspaces || [];
        setWorkspaces(ws);
        if (ws.length > 0) setWorkspaceIdState(ws[0].id);
      })
      .catch(() => {});
  }, []);

  return (
    <div className="min-h-screen bg-[#111315] text-gray-300 font-sans p-6">
      <div className="mb-5 flex justify-between items-start">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-rose-500 to-orange-500 flex items-center justify-center"><Radar size={20} className="text-white" /></div>
            Competitive Intelligence
            <span className="text-xs bg-rose-500/10 text-rose-400 border border-rose-500/30 px-2 py-0.5 rounded-full">Module 14</span>
          </h1>
          <p className="text-gray-500 mt-1 text-sm">Content Radar • Share of Voice • Predictive Trends • Content Gap Auto-Queue</p>
        </div>

        <select value={workspaceIdState} onChange={e => setWorkspaceIdState(+e.target.value)}
          className="bg-[#1A1D21] border border-gray-800 rounded-lg px-3 py-2 text-white text-sm focus:border-rose-500 focus:outline-none">
          {workspaces.map(ws => (
            <option key={ws.id} value={ws.id}>{ws.name} ({ws.domain})</option>
          ))}
        </select>
      </div>

      <div className="flex gap-2 mb-5">
        {(Object.keys(tab_cfg) as Tab[]).map(key => {
          const t = tab_cfg[key];
          const active = activeTab === key;
          return (
            <button key={key} onClick={() => setActiveTab(key)}
              className={\`px-4 py-2.5 rounded-xl text-xs font-semibold flex items-center gap-2 transition-all \$\{active ? \\\`bg-\$\{t.color\}-500/15 text-\$\{t.color\}-400 border border-\$\{t.color\}-500/30 shadow-lg shadow-\$\{t.color\}-500/5\\\` : "bg-[#1A1D21] text-gray-500 border border-gray-800 hover:border-gray-700"\}\`}>
              {t.icon}{t.label}
            </button>
          );
        })}
      </div>

      {activeTab === "radar" && <RadarTab workspaceId={workspaceIdState} />}
      {activeTab === "sov" && <SOVTab workspaceId={workspaceIdState} />}
      {activeTab === "trends" && <TrendsTab workspaceId={workspaceIdState} />}
      {activeTab === "gaps" && <GapsTab workspaceId={workspaceIdState} />}
    </div>
  );
}`;

code = code.replace(/export default function CompetitiveIntelPage\(\) \{[\s\S]*?(?=\n\n\n\/\* ════════════════════════════════════════════════════════════)/, page_code);

fs.writeFileSync('src/app/competitive-intel/page.tsx', code);
console.log('done');
