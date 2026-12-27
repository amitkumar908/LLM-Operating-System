import { useEffect, useState } from 'react';
import { useWindowStore } from './stores/windowStore';
import { useConfigStore } from './stores/configStore';
import Pairing from './components/Pairing';
import AppShell from './components/AppShell';

export default function App() {
  const [paired, setPaired] = useState(false);
  const [expiredSession,setExpiredSession]=useState(false);
  useEffect(() => {
    const expired = () => {
      useWindowStore.setState(useWindowStore.getInitialState());
      useConfigStore.getState().pendingRead?.abort();
      useConfigStore.setState(useConfigStore.getInitialState());
      setExpiredSession(true);setPaired(false);
    };
    window.addEventListener('local-session-expired', expired);
    return () => window.removeEventListener('local-session-expired', expired);
  }, []);
  if (!paired) return <Pairing expired={expiredSession} onPair={() => setPaired(true)} />;
  return <AppShell />;
}
