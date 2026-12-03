-- ============================================================
-- SPY BOT
-- Migration 002: Staff, permissions, prefixes and operations
-- SQLite
-- ============================================================

PRAGMA foreign_keys = ON;

-- ------------------------------------------------------------
-- PROTECTED OWNER
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS protected_owners (
    user_id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (user_id > 0)
);

-- Owner ID is registered by the application from OWNER_ID.
-- The owner record cannot be deleted or changed through SQL.

CREATE TRIGGER IF NOT EXISTS protect_owner_update
BEFORE UPDATE ON protected_owners
BEGIN
    SELECT RAISE(ABORT, 'Protected owner cannot be changed');
END;

CREATE TRIGGER IF NOT EXISTS protect_owner_delete
BEFORE DELETE ON protected_owners
BEGIN
    SELECT RAISE(ABORT, 'Protected owner cannot be deleted');
END;


-- ------------------------------------------------------------
-- STAFF ROLES
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS staff_role_assignments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    role TEXT NOT NULL CHECK (
        role IN (
            'OWNER',
            'SUPERADMIN',
            'TRUSTED',
            'ADMIN',
            'SUPPORT',
            'PAYMENTS',
            'MODERATOR',
            'TESTER'
        )
    ),
    assigned_by INTEGER NOT NULL,
    assigned_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TEXT,
    is_active INTEGER NOT NULL DEFAULT 1
        CHECK (is_active IN (0, 1)),
    note TEXT,
    UNIQUE (user_id, role)
);

CREATE INDEX IF NOT EXISTS idx_staff_user
ON staff_role_assignments(user_id);

CREATE INDEX IF NOT EXISTS idx_staff_role
ON staff_role_assignments(role, is_active);


-- Owner role cannot be removed or disabled by ordinary operations.

CREATE TRIGGER IF NOT EXISTS protect_owner_role_delete
BEFORE DELETE ON staff_role_assignments
WHEN OLD.role = 'OWNER'
BEGIN
    SELECT RAISE(ABORT, 'OWNER role is protected');
END;

CREATE TRIGGER IF NOT EXISTS protect_owner_role_disable
BEFORE UPDATE OF is_active, role ON staff_role_assignments
WHEN OLD.role = 'OWNER'
BEGIN
    SELECT RAISE(ABORT, 'OWNER role is protected');
END;


-- ------------------------------------------------------------
-- PERMISSIONS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS permissions (
    code TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    category TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS role_permissions (
    role TEXT NOT NULL,
    permission_code TEXT NOT NULL,
    granted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (role, permission_code),
    FOREIGN KEY (permission_code)
        REFERENCES permissions(code)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS staff_custom_permissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    permission_code TEXT NOT NULL,
    granted_by INTEGER NOT NULL,
    granted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TEXT,
    is_allowed INTEGER NOT NULL DEFAULT 1
        CHECK (is_allowed IN (0, 1)),
    note TEXT,
    FOREIGN KEY (permission_code)
        REFERENCES permissions(code)
        ON DELETE CASCADE,
    UNIQUE (user_id, permission_code)
);

CREATE INDEX IF NOT EXISTS idx_custom_permissions_user
ON staff_custom_permissions(user_id);


-- Base permission catalog.

INSERT OR IGNORE INTO permissions (code, description, category) VALUES
('players.view', 'Просмотр игроков', 'players'),
('players.search', 'Поиск игроков', 'players'),
('players.block', 'Блокировка игроков', 'players'),
('players.unblock', 'Снятие блокировки', 'players'),
('players.inspect', 'Просмотр подробной информации', 'players'),

('support.view', 'Просмотр обращений', 'support'),
('support.reply', 'Ответы игрокам', 'support'),
('support.assign', 'Назначение ответственных', 'support'),
('support.close', 'Закрытие обращений', 'support'),

('payments.view', 'Просмотр платежей', 'payments'),
('payments.verify', 'Подтверждение переводов', 'payments'),
('payments.create_promo', 'Создание промокодов', 'payments'),
('payments.refund', 'Оформление возвратов', 'payments'),

('economy.view', 'Просмотр экономики', 'economy'),
('economy.adjust', 'Изменение баланса', 'economy'),

('moderation.view', 'Просмотр жалоб', 'moderation'),
('moderation.action', 'Модерация игроков', 'moderation'),

('prefixes.view', 'Просмотр префиксов', 'prefixes'),
('prefixes.manage', 'Назначение и изменение префиксов', 'prefixes'),

('staff.view', 'Просмотр персонала', 'staff'),
('staff.manage_admins', 'Управление обычными администраторами', 'staff'),
('staff.manage_trusted', 'Управление доверенными', 'staff'),
('staff.manage_superadmins', 'Управление суперадминистраторами', 'staff'),
('staff.permissions', 'Изменение разрешений персонала', 'staff'),

('stats.view', 'Просмотр статистики', 'statistics'),
('audit.view', 'Просмотр журнала действий', 'audit'),

('bugs.view', 'Просмотр баг-репортов', 'beta'),
('bugs.manage', 'Обработка баг-репортов', 'beta'),
('beta.manage', 'Управление тестировщиками', 'beta'),

('settings.view', 'Просмотр настроек', 'settings'),
('settings.manage', 'Изменение настроек', 'settings');


-- ------------------------------------------------------------
-- PLAYER PREFIXES
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS player_prefixes (
    user_id INTEGER PRIMARY KEY,
    prefix TEXT NOT NULL,
    assigned_by INTEGER NOT NULL,
    assigned_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active INTEGER NOT NULL DEFAULT 1
        CHECK (is_active IN (0, 1)),
    CHECK (length(prefix) BETWEEN 1 AND 32)
);

CREATE TABLE IF NOT EXISTS prefix_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    old_prefix TEXT,
    new_prefix TEXT,
    changed_by INTEGER NOT NULL,
    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reason TEXT
);

CREATE INDEX IF NOT EXISTS idx_prefix_history_user
ON prefix_history(user_id);


-- ------------------------------------------------------------
-- FINANCIAL LEDGER
-- Separate from in-game wallet transactions.
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS payment_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    buyer_id INTEGER NOT NULL,
    buyer_name TEXT,
    product_type TEXT NOT NULL CHECK (
        product_type IN (
            'SPINS',
            'CARD',
            'OTHER'
        )
    ),
    product_description TEXT NOT NULL,
    amount_rub INTEGER NOT NULL CHECK (amount_rub >= 0),
    amount_spins INTEGER NOT NULL DEFAULT 0
        CHECK (amount_spins >= 0),
    payment_method TEXT,
    payment_reference TEXT,
    promo_code_id INTEGER,
    handled_by INTEGER,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (
        status IN (
            'pending',
            'awaiting_verification',
            'confirmed',
            'rejected',
            'cancelled',
            'refunded',
            'partially_refunded'
        )
    ),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    verified_at TEXT,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    note TEXT
);

CREATE INDEX IF NOT EXISTS idx_payments_buyer
ON payment_records(buyer_id);

CREATE INDEX IF NOT EXISTS idx_payments_status
ON payment_records(status);

CREATE INDEX IF NOT EXISTS idx_payments_created
ON payment_records(created_at);


CREATE TABLE IF NOT EXISTS payment_verifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    payment_id INTEGER NOT NULL,
    verified_by INTEGER NOT NULL,
    verification_status TEXT NOT NULL CHECK (
        verification_status IN (
            'confirmed',
            'rejected',
            'needs_review'
        )
    ),
    evidence_reference TEXT,
    note TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (payment_id)
        REFERENCES payment_records(id)
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_payment_verifications_payment
ON payment_verifications(payment_id);


-- ------------------------------------------------------------
-- REFUNDS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS refund_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    payment_id INTEGER NOT NULL,
    requested_by INTEGER NOT NULL,
    approved_by INTEGER,
    refund_type TEXT NOT NULL CHECK (
        refund_type IN (
            'SPINS',
            'REAL_MONEY'
        )
    ),
    amount_rub INTEGER NOT NULL DEFAULT 0
        CHECK (amount_rub >= 0),
    amount_spins INTEGER NOT NULL DEFAULT 0
        CHECK (amount_spins >= 0),
    status TEXT NOT NULL DEFAULT 'requested' CHECK (
        status IN (
            'requested',
            'approved',
            'rejected',
            'paid',
            'completed'
        )
    ),
    reason TEXT NOT NULL,
    payment_reference TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT,
    FOREIGN KEY (payment_id)
        REFERENCES payment_records(id)
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_refunds_payment
ON refund_records(payment_id);

CREATE INDEX IF NOT EXISTS idx_refunds_status
ON refund_records(status);


-- ------------------------------------------------------------
-- SUPPORT TICKETS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS support_tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    category TEXT NOT NULL CHECK (
        category IN (
            'payment',
            'purchase',
            'bug',
            'complaint',
            'account',
            'question',
            'other'
        )
    ),
    subject TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new' CHECK (
        status IN (
            'new',
            'in_progress',
            'waiting',
            'resolved',
            'closed'
        )
    ),
    assigned_to INTEGER,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    closed_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_support_user
ON support_tickets(user_id);

CREATE INDEX IF NOT EXISTS idx_support_status
ON support_tickets(status);

CREATE INDEX IF NOT EXISTS idx_support_assignee
ON support_tickets(assigned_to);


CREATE TABLE IF NOT EXISTS support_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL,
    sender_id INTEGER NOT NULL,
    sender_type TEXT NOT NULL CHECK (
        sender_type IN (
            'PLAYER',
            'STAFF',
            'SYSTEM'
        )
    ),
    message TEXT NOT NULL,
    attachment_file_id TEXT,
    is_internal INTEGER NOT NULL DEFAULT 0
        CHECK (is_internal IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (ticket_id)
        REFERENCES support_tickets(id)
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_support_messages_ticket
ON support_messages(ticket_id, created_at);


-- ------------------------------------------------------------
-- BUG REPORTS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS bug_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    description TEXT NOT NULL,
    steps_to_reproduce TEXT,
    attachment_file_id TEXT,
    environment TEXT NOT NULL DEFAULT 'production' CHECK (
        environment IN (
            'production',
            'beta',
            'test'
        )
    ),
    app_version TEXT,
    status TEXT NOT NULL DEFAULT 'new' CHECK (
        status IN (
            'new',
            'in_progress',
            'testing',
            'fixed',
            'rejected'
        )
    ),
    assigned_to INTEGER,
    resolution_note TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_bug_reports_status
ON bug_reports(status);

CREATE INDEX IF NOT EXISTS idx_bug_reports_user
ON bug_reports(user_id);


-- ------------------------------------------------------------
-- BETA ACCESS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS beta_access (
    user_id INTEGER PRIMARY KEY,
    granted_by INTEGER NOT NULL,
    granted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TEXT,
    is_active INTEGER NOT NULL DEFAULT 1
        CHECK (is_active IN (0, 1)),
    note TEXT
);

CREATE INDEX IF NOT EXISTS idx_beta_access_active
ON beta_access(is_active);


-- ------------------------------------------------------------
-- FEATURE FLAGS
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS feature_flags (
    flag_key TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    is_enabled INTEGER NOT NULL DEFAULT 0
        CHECK (is_enabled IN (0, 1)),
    environment TEXT NOT NULL DEFAULT 'production' CHECK (
        environment IN (
            'production',
            'beta',
            'test',
            'all'
        )
    ),
    updated_by INTEGER,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);


-- ------------------------------------------------------------
-- STAFF AUDIT LOG
-- Append-only history of staff actions.
-- ------------------------------------------------------------

CREATE TABLE IF NOT EXISTS staff_audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id INTEGER NOT NULL,
    actor_role TEXT,
    action TEXT NOT NULL,
    target_id INTEGER,
    target_type TEXT,
    details TEXT,
    result TEXT NOT NULL DEFAULT 'success' CHECK (
        result IN (
            'success',
            'failure',
            'denied'
        )
    ),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_staff_audit_actor
ON staff_audit_log(actor_id);

CREATE INDEX IF NOT EXISTS idx_staff_audit_target
ON staff_audit_log(target_type, target_id);

CREATE INDEX IF NOT EXISTS idx_staff_audit_created
ON staff_audit_log(created_at);


CREATE TRIGGER IF NOT EXISTS staff_audit_no_update
BEFORE UPDATE ON staff_audit_log
BEGIN
    SELECT RAISE(ABORT, 'Audit log is append-only');
END;

CREATE TRIGGER IF NOT EXISTS staff_audit_no_delete
BEFORE DELETE ON staff_audit_log
BEGIN
    SELECT RAISE(ABORT, 'Audit log is append-only');
END;


-- ------------------------------------------------------------
-- VERSION
-- ------------------------------------------------------------

PRAGMA user_version = 2;
