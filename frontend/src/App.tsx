import { useState } from 'react'
import { LibraryScreen } from './screens/LibraryScreen'
import { ReportScreen } from './screens/ReportScreen'
import { emptyFilters } from './types'
import type { ReportFilters } from './types'
import './App.css'
function App() {
  const [reportFilters, setReportFilters] = useState<ReportFilters>(emptyFilters)
  const [activeTab, setActiveTab] = useState<'library' | 'report'>('library')
  return <div className="app"><header className="app-header"><div className="header-inner"><a className="brand" href="./" aria-label="VibeGenie home"><svg width="28" height="28" viewBox="0 0 28 28" fill="none" aria-hidden="true"><path d="M5 11v6m6-12v18m6-15v12m6-9v6" stroke="currentColor" strokeWidth="3" strokeLinecap="round" /></svg>VibeGenie</a></div></header>
    <div className="workspace"><nav className="tabs" aria-label="Library views"><button aria-current={activeTab === 'library' ? 'page' : undefined} onClick={() => setActiveTab('library')}>My Library</button><button aria-current={activeTab === 'report' ? 'page' : undefined} onClick={() => setActiveTab('report')}>Library Report</button></nav><main>{activeTab === 'library' ? <LibraryScreen /> : <ReportScreen filters={reportFilters} onApply={setReportFilters} />}</main><footer className="app-footer">VibeGenie <span>Music discovery starts with your library.</span></footer></div></div>
}
export default App
