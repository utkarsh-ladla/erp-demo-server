-- Migration: Dashboard Module
-- Description: Create table for dashboard widgets
-- Date: 2026-02-12

CREATE TABLE IF NOT EXISTS dashboard_widgets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL,
    type VARCHAR(50) NOT NULL,
    config JSONB DEFAULT '{}',
    position INTEGER DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_dashboard_widgets_created_at ON dashboard_widgets(created_at);
CREATE INDEX IF NOT EXISTS idx_dashboard_widgets_position ON dashboard_widgets(position);
CREATE INDEX IF NOT EXISTS idx_dashboard_widgets_is_active ON dashboard_widgets(is_active);
