
-- Migration: 013_refactor_dealer_schema
-- Date: 2026-02-12
-- Purpose: Split Dealer entity into 'dealers' table (business data) and 'users' table (login data).

-- 0. Create sequence for dealer codes
CREATE SEQUENCE IF NOT EXISTS dealer_code_seq START WITH 1;

-- 1. Create dealers table
CREATE TABLE IF NOT EXISTS dealers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dealer_code VARCHAR(50) UNIQUE NOT NULL,
    business_name VARCHAR(100) NOT NULL,
    owner_name VARCHAR(100),
    mobile VARCHAR(20) NOT NULL,
    email VARCHAR(255),
    address TEXT,
    area VARCHAR(100),
    credit_limit DECIMAL(10, 2) DEFAULT 0,
    salesman_id UUID REFERENCES users(id), -- Assigned salesman
    telecaller_id UUID REFERENCES users(id), -- Assigned telecaller
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Add dealer_id to users table
ALTER TABLE users ADD COLUMN IF NOT EXISTS dealer_id UUID REFERENCES dealers(id);

-- 3. Migrate existing dealers (users with role='dealer') to dealers table
-- This is a best-effort migration. 
-- We assume 'name' in users is 'business_name' for now, or 'owner_name'. 
-- Let's treat user.name as business_name.
DO $$
DECLARE
    dealer_user RECORD;
    new_dealer_id UUID;
BEGIN
    FOR dealer_user IN SELECT * FROM users WHERE role = 'dealer' LOOP
        -- Create dealer record
        INSERT INTO dealers (
            dealer_code, 
            business_name, 
            owner_name, 
            mobile, 
            email, 
            is_active, 
            created_at
        )
        VALUES (
            COALESCE(dealer_user.dealer_code, 'DLR-' || substring(dealer_user.id::text, 1, 8)), -- Fallback code
            dealer_user.name,
            dealer_user.name, -- Use same name for owner for now
            dealer_user.mobile,
            dealer_user.email,
            dealer_user.is_active,
            dealer_user.created_at
        )
        RETURNING id INTO new_dealer_id;

        -- Update user record with dealer_id
        UPDATE users SET dealer_id = new_dealer_id WHERE id = dealer_user.id;
    END LOOP;
END $$;

-- 4. Create indexes
CREATE INDEX IF NOT EXISTS idx_dealers_salesman ON dealers(salesman_id);
CREATE INDEX IF NOT EXISTS idx_dealers_telecaller ON dealers(telecaller_id);
