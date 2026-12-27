import {desktopPaletteKey} from './commands';
import Desktop from './Desktop';
import WindowManager from './WindowManager';
import Taskbar from './Taskbar';

type Props={restoreTasks?:()=>void;restoreMemory?:()=>void;onAssistant:()=>void; onLauncher:()=>void; visible:boolean; configured:boolean; minimized:boolean};
export default function DesktopTools({onAssistant,onLauncher,restoreTasks,restoreMemory,visible,configured,minimized}: Props) {
  return <div className="desktop-tools" onKeyDown={e=>{
    if (desktopPaletteKey(e.nativeEvent)) {e.preventDefault();onLauncher();}
  }}>
    <div className="os-frame"><Desktop onLauncher={onLauncher}/>
      <div className="os-windows-layer"><WindowManager visible={visible} configured={configured}/></div></div>
    <Taskbar restoreTasks={restoreTasks} restoreMemory={restoreMemory} minimized={minimized} visible={visible} onLauncher={onLauncher} onAssistant={onAssistant}/>
  </div>;
}
