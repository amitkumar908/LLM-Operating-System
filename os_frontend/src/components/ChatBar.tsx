import { Icon, IconButton, LoadingIndicator } from '../ui/controls';
import { executePrompt } from '../api';
import { useState, useRef, useEffect, useCallback } from 'react';
import { createPortal } from 'react-dom';

interface Message {
    id: string;
    role: 'user' | 'assistant' | 'error';
    content: string;
    streaming?: boolean;
}

// ── Floating panel rendered via portal into document.body ─────
function ChatPanel({
    messages, busy, minimized, pos,
    onPointerDown, onPointerMove, onPointerUp,
    onMinimize, onClear, onClose, onPlace,
    bottomRef,
}: {
    messages: Message[];
    busy: boolean;
    minimized: boolean;
    pos: { x: number; y: number };
    onPointerDown: (e: React.PointerEvent<HTMLDivElement>) => void;
    onPointerMove: (e: React.PointerEvent<HTMLDivElement>) => void;
    onPointerUp: () => void;
    onPlace: (position: string) => void;
    onMinimize: () => void;
    onClear: () => void;
    onClose: () => void;
    bottomRef: React.RefObject<HTMLDivElement | null>;
}) {
    return createPortal(
        <div className="ww-chat-panel" role="region" aria-label="Quick chat responses" style={{ left: `clamp(0px, ${pos.x}px, calc(100% - var(--quick-width)))`, top: `clamp(0px, ${pos.y}px, calc(100% - var(--quick-height)))` }}>
            <div className="chat-panel-bar" onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp}>
                {busy ? <LoadingIndicator>Thinking…</LoadingIndicator> : <span>AI Assistant</span>}
                <div className="win-controls">
                    <select aria-label="Move chat panel" value="" onChange={e=>onPlace(e.target.value)}>
                        <option value="" disabled>Move panel</option>
                        <option value="top-left">Top left</option><option value="top-right">Top right</option>
                        <option value="bottom-left">Bottom left</option><option value="bottom-right">Bottom right</option>
                    </select>
                    <IconButton icon={minimized ? 'maximize' : 'minimize'} label={minimized ? 'Expand' : 'Minimize'} onClick={onMinimize} />
                    <IconButton icon="trash" label="Delete all messages" onClick={onClear} />
                    <IconButton icon="close" label="Close panel" onClick={onClose} />
                </div>
            </div>
            {!minimized && <div className="ww-chat-messages">
                {messages.map(msg => <div key={msg.id} className={'ww-msg ww-msg--' + msg.role}>
                    <small>{msg.role === 'user' ? 'You' : msg.role === 'error' ? 'Request failed' : 'Assistant'}</small>
                    <pre>{msg.content || (msg.streaming ? 'Waiting for response…' : '')}</pre>
                </div>)}
                <div ref={bottomRef} />
            </div>}
        </div>,
        document.body,
    );
}

// ── Main ChatBar component ─────────────────────────────────────
export default function ChatBar({ visible = true }: { visible?: boolean }) {
    const [input, setInput] = useState('');
    const [messages, setMessages] = useState<Message[]>([]);
    const [busy, setBusy] = useState(false);
    const [panelOpen, setPanelOpen] = useState(false);
    const [minimized, setMinimized] = useState(false);
    const [panelPos, setPanelPos] = useState({ x: 0, y: 0 });
    const [positioned, setPositioned] = useState(false);

    const toggleRef = useRef<HTMLButtonElement>(null);
    const inputRef = useRef<HTMLInputElement>(null);
    const dragRef = useRef<{ mx: number; my: number; px: number; py: number } | null>(null);
    const bottomRef = useRef<HTMLDivElement>(null);
    const userId = useRef('user-' + Math.random().toString(36).slice(2, 8));

    // Scroll to bottom on new messages
    useEffect(() => {
        if (!minimized) {
            const t = setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: 'auto' }), 80);
            return () => clearTimeout(t);
        }
    }, [messages, minimized]);

    const openPanel = useCallback(() => {
        if (!positioned) {
            setPanelPos({
                x: Math.max(0, Math.round(window.innerWidth / 2 - 220)),
                y: Math.round(window.innerHeight / 2 - 240),
            });
            setPositioned(true);
        }
        setPanelOpen(true);
        setMinimized(false);
    }, [positioned]);

    const updateLast = useCallback((patch: Partial<Message>) => {
        setMessages(prev => {
            const next = [...prev];
            for (let i = next.length - 1; i >= 0; i--) {
                if (next[i].role === 'assistant' || next[i].role === 'error') {
                    next[i] = { ...next[i], ...patch };
                    break;
                }
            }
            return next;
        });
    }, []);

    const send = useCallback(async () => {
        const prompt = input.trim();
        if (!prompt || busy) return;
        setInput('');
        openPanel();
        setBusy(true);
        const uid = Date.now().toString();
        setMessages(prev => [
            ...prev,
            { id: uid + '-u', role: 'user', content: prompt },
            { id: uid + '-a', role: 'assistant', content: '', streaming: true },
        ]);
        try {
            const content = await executePrompt(prompt, userId.current);
            updateLast({ content, streaming: false });
        } catch (err) {
            updateLast({
                content: err instanceof Error ? err.message : 'Request failed',
                streaming: false, role: 'error',
            });
        } finally { setBusy(false); }
    }, [input, busy, updateLast, openPanel]);

    const handleKey = useCallback((e: React.KeyboardEvent<HTMLInputElement>) => {
        if (e.nativeEvent.isComposing || e.nativeEvent.keyCode === 229 || e.repeat || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
        if (e.key === 'Enter') { e.preventDefault(); send(); }
    }, [send]);

    // Drag handlers
    const onPointerDown = useCallback((e: React.PointerEvent<HTMLDivElement>) => {
        if ((e.target as HTMLElement).closest('button,select')) return;
        e.currentTarget.setPointerCapture(e.pointerId);
        const rect = e.currentTarget.parentElement!.getBoundingClientRect();
        dragRef.current = { mx: e.clientX, my: e.clientY, px: rect.left, py: rect.top };
    }, []);

    const onPointerMove = useCallback((e: React.PointerEvent<HTMLDivElement>) => {
        if (!dragRef.current) return;
        setPanelPos({
            x: Math.max(0, Math.min(window.innerWidth, dragRef.current.px + e.clientX - dragRef.current.mx)),
            y: Math.max(0, Math.min(window.innerHeight - 52, dragRef.current.py + e.clientY - dragRef.current.my)),
        });
    }, []);

    const onPointerUp = useCallback(() => { dragRef.current = null; }, []);

    const clearAll = useCallback(() => {
        inputRef.current?.focus();
        setMessages([]); setPanelOpen(false);
        setMinimized(false); setPositioned(false);
    }, []);

    const responseCount = messages.filter(m => m.role !== 'user').length;

    return (
        <>
            {/* Portal-rendered panel — escapes all overflow/clip parents */}
            {visible && panelOpen && messages.length > 0 && (
                <ChatPanel
                    messages={messages}
                    busy={busy}
                    minimized={minimized}
                    pos={panelPos}
                    onPointerDown={onPointerDown}
                    onPointerMove={onPointerMove}
                    onPointerUp={onPointerUp}
                    onMinimize={() => setMinimized(m => !m)}
                    onClear={clearAll}
                    onClose={() => {setPanelOpen(false);toggleRef.current?.focus();}}
                    onPlace={place => setPanelPos({
                        x: place.endsWith('right') ? window.innerWidth : 0,
                        y: place.startsWith('bottom') ? window.innerHeight : 0,
                    })}
                    bottomRef={bottomRef}
                />
            )}

            {/* Pill input bar */}
            <div className={'ww-chat-pill' + (busy ? ' ww-chat-pill--busy' : '')}>
                <input
                    ref={inputRef} aria-label="Quick chat" className="ww-chat-input"
                    value={input}
                    onChange={e => setInput(e.target.value)}
                    onKeyDown={handleKey}
                    onFocus={() => { if (messages.length > 0) openPanel(); }}
                    placeholder={busy ? 'Thinking…' : 'Ask something'}
                    readOnly={busy} aria-disabled={busy || undefined}
                    spellCheck={false}
                    autoComplete="off"
                />
                {responseCount > 0 && (
                    <button ref={toggleRef} className="ww-chat-toggle" aria-expanded={panelOpen && !minimized} aria-label="Quick chat responses"
                        onClick={() => {
                            if (!panelOpen) openPanel();
                            else if (minimized) setMinimized(false);
                            else setMinimized(true);
                        }}>
                        {panelOpen && !minimized ? '▼' : '▲'} {responseCount}
                    </button>
                )}
                <button className="ww-chat-send" aria-label="Send (Enter)"
                    onClick={send} disabled={busy || !input.trim()} title="Send (Enter)">
                    <Icon name="send" />
                </button>
            </div>
        </>
    );
}
