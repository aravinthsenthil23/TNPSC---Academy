-- TNPSC AI Academy - PostgreSQL Initialization Script
-- Ensures required extensions for vector similarity search and UUID generation.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS pg_trgm;
