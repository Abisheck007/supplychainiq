
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Bell, LogOut, Menu, Search } from "lucide-react";
import { logout } from "../../services/auth";
import { getSettings, type AdminInfo } from "../../services/settings";

interface HeaderProps {
  onMenuClick: () => void;
}

export default function Header({ onMenuClick }: HeaderProps) {
  const navigate = useNavigate();
  const actionsRef = useRef<HTMLDivElement | null>(null);

  const [search, setSearch] = useState("");
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [logoutConfirm, setLogoutConfirm] = useState(false);
  const [admin, setAdmin] = useState<AdminInfo | null>(null);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (
        actionsRef.current &&
        !actionsRef.current.contains(event.target as Node)
      ) {
        setProfileOpen(false);
        setNotificationsOpen(false);
        setLogoutConfirm(false);
      }
    }

    document.addEventListener("mousedown", handleClickOutside);

    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
    };
  }, []);

  function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSearch("");
    navigate("/dashboard");
  }

  function openProfile() {
    setProfileOpen(true);
    setNotificationsOpen(false);
    setLogoutConfirm(false);

    void getSettings()
      .then((response) => setAdmin(response.admin))
      .catch(() => setAdmin(null));
  }

  function handleLogoutClick() {
    // Keep the menu open and switch it into the
    // logout confirmation step.
    setLogoutConfirm(true);
  }

  function handleLogoutCancel() {
    setLogoutConfirm(false);
    setProfileOpen(true);
  }

  function handleLogoutConfirm() {
    logout();
    setProfileOpen(false);
    setLogoutConfirm(false);
    navigate("/login", { replace: true });
  }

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

      <div className="header-actions" ref={actionsRef}>
        <form className="header-search" onSubmit={handleSearchSubmit}>
          <Search size={17} />
          <input
            aria-label="Search"
            placeholder="Search workspace..."
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </form>

        <div className="header-notifications">
          <button
            className="icon-button"
            aria-label="Notifications"
            title="Notifications"
            onClick={() => {
              setNotificationsOpen((open) => !open);
              setProfileOpen(false);
              setLogoutConfirm(false);
            }}
          >
            <Bell size={19} />
          </button>

          {notificationsOpen && (
            <div className="notifications-panel">
              <h3>Notifications</h3>
              <p className="notifications-empty">
                No notifications yet. Approval and risk alerts will appear here.
              </p>
            </div>
          )}
        </div>

        <div className="header-profile">
          <div
            className="avatar"
            title="User profile"
            onClick={() => {
              if (profileOpen) {
                setProfileOpen(false);
                setLogoutConfirm(false);
              } else {
                openProfile();
              }
            }}
          >
            SC
          </div>

          {profileOpen && (
            <div className="profile-menu">
              {logoutConfirm ? (
                <div className="profile-menu-confirm">
                  <p>Log out of SupplyChainIQ?</p>
                  <button
                    className="profile-menu-confirm-action"
                    type="button"
                    onClick={handleLogoutConfirm}
                  >
                    Yes, log me out
                  </button>
                  <button
                    className="profile-menu-cancel"
                    type="button"
                    onClick={handleLogoutCancel}
                  >
                    Cancel
                  </button>
                </div>
              ) : (
                <>
                  <div className="profile-menu-header">
                    <strong>{admin?.full_name ?? "Administrator"}</strong>
                    <span>{admin?.email ?? ""}</span>
                  </div>
                  <button
                    className="profile-menu-item"
                    type="button"
                    onClick={handleLogoutClick}
                  >
                    <LogOut size={16} />
                    Log out
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
