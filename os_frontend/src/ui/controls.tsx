import { useId, type ButtonHTMLAttributes, type ComponentProps, type ReactNode } from 'react';

const paths = {
  bell: 'M5 16h14l-2-3V9a5 5 0 0 0-10 0v4H5z M10 19a2 2 0 0 0 4 0',
  search: 'M20 20l-5-5 M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0z',
  mark: 'M3 15 12 3l9 6-9 12-9-6z M7 16l8-10 M11 18l7-10',
  edit: 'M13 5H5v14h14v-8 M10 14l1-4 7-7 3 3-7 7z',
  caret: 'm7 10 5 5 5-5', copy: 'M8 8h12v13H8z M4 16V3h12',
  stop: 'M6 6h12v12H6z', check: 'm4 12 5 5L20 6', menu: 'M4 6h16M4 12h12M4 18h16',
  assistant: 'M4 5h16v11H9l-5 4z M8 9h8m-8 3h5',
  tasks: 'M4 6l1 1 2-3m3 2h10M4 12l1 1 2-3m3 2h10M4 18h3m3 0h10',
  rail: 'M3 5h18v14H3z M9 5v14',
  desktop: 'M3 4h18v13H3z M12 17v3m-4 0h8',
  plus: 'M12 5v14M5 12h14',
  terminal: 'M4 5h16v14H4z M7 9l3 3-3 3 M12 15h4',
  settings: 'M4 7h9m4 0h3M4 17h3m4 0h9 M13 4v6h4V4z M7 14v6h4v-6z',
  folder: 'M3 6h7l2 3h9v10H3z',
  file: 'M6 3h8l4 4v14H6z M14 3v5h4 M9 12h6m-6 4h6',
  lock: 'M5 10h14v11H5z M8 10V7a4 4 0 0 1 8 0v3',
  close: 'M6 6l12 12M18 6L6 18',
  minimize: 'M5 16h14', maximize: 'M5 5h14v14H5z', restore: 'M4 8h12v12H4z M8 4h12v12',
  send: 'M12 19V5m-6 6 6-6 6 6', trash: 'M4 7h16M9 7V4h6v3M7 8l1 12h8l1-12',
  model: 'M6 6h12v12H6z M9 3v3m6-3v3M9 18v3m6-3v3M3 9h3m-3 6h3m12-6h3m-3 6h3',
  plug: 'M8 3v5m8-5v5M6 8h12v3a6 6 0 0 1-12 0z M12 17v4',
  source: 'M4 5h6l2 2 2-2h6v13h-6l-2 2-2-2H4z M12 7v13',
} as const;
export type IconName = keyof typeof paths;
export function Icon({ name }: { name: IconName }) {
  return <svg className="ui-icon" aria-hidden="true" focusable="false" viewBox="0 0 24 24"
    fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round">
    <path d={paths[name]} />
  </svg>;
}
type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement>;
export function Button({ variant = 'default', className = '', ...props }: ButtonProps & { variant?: 'default' | 'primary' }) {
  return <button type="button" className={`ui-button ui-button--${variant} ${className}`} {...props} />;
}
export function IconButton({ icon, label, className = '', ...props }: ButtonProps & { icon: IconName; label: string }) {
  return <button type="button" title={label} aria-label={label} className={'ui-icon-button ' + className} {...props}><Icon name={icon} /></button>;
}
export function Dialog({ title, children, ...props }: ComponentProps<'dialog'> & { title: string }) {
  const heading = useId();
  return <dialog {...props} aria-labelledby={heading}><h2 id={heading}>{title}</h2>{children}</dialog>;
}
export type Tone = 'success' | 'warning' | 'error' | 'info';
export function StatusBadge({ tone, children }: { tone: Tone; children: ReactNode }) {
  return <span className={'status-badge tone-' + tone}>{children}</span>;
}
export function LoadingIndicator({ children }: { children: ReactNode }) {
  return <p role="status" className="loading-indicator"><span aria-hidden="true" />{children}</p>;
}
export function ErrorState({ children }: { children: ReactNode }) {
  return <p role="alert" className="error-state">{children}</p>;
}
export function SidebarItem({ selected, children, ...props }: ButtonProps & { selected: boolean }) {
  return <button type="button" aria-current={selected ? 'true' : undefined} className="settings-nav-item" {...props}>{children}</button>;
}
export function CitationLink(props: ButtonProps) {
  return <button type="button" className="citation-link" {...props}><Icon name="source" />{props.children}</button>;
}
export function SourceExcerpt({ path, excerpt }: { path: string; excerpt: string }) {
  return <figure className="source-excerpt"><figcaption>{path}</figcaption>{'\n'}<blockquote>{excerpt}</blockquote></figure>;
}
