import { useEffect, useState } from "react";
import { api, setToken } from "../api";
import { useApp } from "../store";
import { Icon } from "./ui";

const PHRASE = "DELETE MY STASH";

/** Your data: download a copy of everything, or delete the account and every save. */
export function AccountPanel() {
  const { accountOpen, setAccountOpen, me, toast } = useApp();
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState("");

  useEffect(() => {
    if (!accountOpen) return;
    setTyped("");
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setAccountOpen(false);
    window.addEventListener("keydown", onKey);
    document.body.classList.add("locked");
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.classList.remove("locked");
    };
  }, [accountOpen, setAccountOpen]);

  if (!accountOpen) return null;
  const ready = typed.trim().toUpperCase().replace(/\s+/g, " ") === PHRASE;

  async function download() {
    setBusy("export");
    try {
      const blob = await api.exportData();
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "my-stash.json";
      a.click();
      URL.revokeObjectURL(a.href);
    } catch (e) {
      toast((e as Error).message);
    } finally {
      setBusy("");
    }
  }

  async function remove() {
    setBusy("delete");
    try {
      await api.deleteAccount(typed);
      setToken(null);
      window.location.replace("/data-deletion?done=1");
    } catch (e) {
      toast((e as Error).message);
      setBusy("");
    }
  }

  return (
    <div className="viewer-wrap" onClick={(e) => e.target === e.currentTarget && setAccountOpen(false)}>
      <div className="viewer reminders account" role="dialog" aria-modal="true" aria-label="Account">
        <button className="close" onClick={() => setAccountOpen(false)} aria-label="Close"><Icon name="x" /></button>
        <header className="page-head">
          <span className="kicker">Account</span>
          <h2 className="mega small">Your data</h2>
          <p className="lede">Everything in your stash is yours. Take a copy any time, or delete it all.</p>
        </header>

        <ol className="channels plain">
          <li className="channel">
            <div className="channel-head"><b>{me.name}</b>
              <span className={`state ${me.instagram_linked ? "ok" : "off"}`}>{me.instagram_linked ? "Instagram linked" : "Instagram not linked"}</span></div>
            <p>{me.email ? <>Email for reminders: <b>{me.email}</b></> : "No email saved."}</p>
          </li>

          <li className="channel">
            <div className="channel-head"><b>Download my data</b></div>
            <p>One file with your saves, notes, piles, reminders and the messages Stash sent you.</p>
            <button className="pill" disabled={busy === "export"} onClick={download}>
              {busy === "export" ? "Preparing…" : "Download (JSON)"}
            </button>
          </li>

          <li className="channel danger-zone">
            <div className="channel-head"><b>Delete my account</b></div>
            <p>Deletes your account, every save, pile, note and reminder, and unlinks your Instagram. It happens right away and
              can't be undone. Backups clear within 14 days.</p>
            <label className="field-label" htmlFor="delete-confirm">Type <b>{PHRASE}</b> to confirm</label>
            <div className="email-row">
              <input id="delete-confirm" value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off"
                autoCapitalize="characters" spellCheck={false} placeholder={PHRASE} />
              <button className="pill danger-btn" disabled={!ready || busy === "delete"} onClick={remove}>
                <Icon name="trash" size={14} />{busy === "delete" ? "Deleting…" : "Delete"}
              </button>
            </div>
          </li>
        </ol>

        <p className="meta legal-links">
          <a href="/privacy" target="_blank" rel="noopener">Privacy policy</a> · <a href="/terms" target="_blank" rel="noopener">Terms</a> ·{" "}
          <a href="/data-deletion" target="_blank" rel="noopener">How deletion works</a>
        </p>
      </div>
    </div>
  );
}
