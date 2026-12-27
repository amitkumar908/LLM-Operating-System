import { useEffect, useState } from 'react';
import { useWindowStore } from './stores/windowStore';
import { useConfigStore } from './stores/configStore';
import Pairing from './components/Pairing';
import Desktop from './components/Desktop';
import Taskbar from './components/Taskbar';
import WindowManager from './components/WindowManager';

export default function App() {
  const [paired, setPaired] = useState(false);
  useEffect(() => {
    const expired = () => {
      useWindowStore.setState({windows: {}});
      useConfigStore.setState(useConfigStore.getInitialState());
      setPaired(false);
    };
    window.addEventListener('local-session-expired', expired);
    return () => window.removeEventListener('local-session-expired', expired);
  }, []);
  if (!paired) return <Pairing onPair={() => setPaired(true)} />;
  return (
    <div className="os-shell">
      <div className="os-frame">
        <Desktop />
        <div className="os-windows-layer">
          <WindowManager />
        </div>
      </div>
      <Taskbar />
    </div>
  );
}
