import { useEffect, useState, type ComponentProps } from 'react';
import { LoadingIndicator } from '../ui/controls';
import type FileViewer from './apps/FileViewer';

type Viewer = typeof FileViewer;
let loaded: Viewer | undefined;

export default function FilesOnDemand(props: ComponentProps<Viewer>) {
  const [View, setView] = useState(() => loaded);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (View) return;
    let active = true;
    import('./apps/FileViewer').then(module => {
      loaded = module.default;
      if (active) setView(() => module.default);
    }, () => {
      if (active) setFailed(true);
    });
    return () => { active = false; };
  }, [View, attempt]);

  if (View) return <View {...props} />;
  if (failed) return <div role="alert">Files could not load. <button onClick={() => {
    setFailed(false);
    setAttempt(value => value + 1);
  }}>Retry opening Files</button></div>;
  return <LoadingIndicator>Opening Files…</LoadingIndicator>;
}
