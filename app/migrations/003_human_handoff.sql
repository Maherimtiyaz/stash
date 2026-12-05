-- Someone asked to talk to a person: the bot stays quiet in that chat for a while (app/bot.py).
CREATE TABLE handoffs (
    igsid        TEXT PRIMARY KEY,
    requested_at TEXT NOT NULL
);
