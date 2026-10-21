
import { Bell, Menu, Search } from "lucide-react";

interface HeaderProps {
  onMenuClick: () => void;
}

export default function Header({ onMenuClick }: HeaderProps) {
  return (
    <header className="app-header">
      <div className="header-left">
        <button
          className="icon-button menu-button"
          onClick={onMenuClick}
          aria-label="Open navigation"
        >
          <Menu size={21} />
        </button>

        <div>
          <span className="header-eyebrow">SUPPLY CHAIN PLATFORM</span>
          <h1>SupplyChainIQ</h1>
        </div>
      </div>

      <div className="header-actions">
        <div className="header-search">
          <Search size={17} />
          <input
            aria-label="Search"
            placeholder="Search workspace..."
            disabled
          />
          <span className="search-shortcut">Coming soon</span>
        </div>

        <button
          className="icon-button"
          aria-label="Notifications"
          title="Notifications"
          disabled
        >
          <Bell size={19} />
        </button>

        <div className="avatar" title="User profile">
          SC
        </div>
      </div>
    </header>
  );
}
