# Manage Database

Handles all database operations including migrations, seeding, and maintenance.

## What this skill does

1. **Run migrations**: Applies pending database schema changes using Alembic
2. **Rollback migrations**: Reverts to a previous migration version
3. **Seed database**: Populates database with initial data (test users, sample sources)
4. **Backup database**: Creates database backups
5. **Restore database**: Restores from a backup
6. **Reset database**: Drops and recreates all tables (development only)
7. **Check integrity**: Validates database integrity and constraints

## When to use this skill

Use this skill when:
- After schema changes (run migrations)
- Setting up a new development environment (seed database)
- Before deploying schema changes to production (check migrations)
- When database corruption is suspected (check integrity)
- For periodic backups (backup database)
- When resetting development environment (reset database)

## Requirements

- PostgreSQL must be running and accessible
- DATABASE_URL environment variable must be set
- Alembic must be installed (included in requirements.txt)
- Sufficient permissions for database operations

## Input parameters

The skill will prompt for:
- **operation**: One of: migrate, rollback, seed, backup, restore, reset, check (required)
- **migration_version**: Target version for rollback (required for rollback operation)
- **backup_path**: Path for backup file (required for backup/restore)
- **confirm**: Confirmation for destructive operations (reset, restore)

## Safety warnings

- **reset operation**: Will delete all data - requires explicit confirmation
- **rollback operation**: May cause data loss if not careful - requires version specification
- **restore operation**: Will overwrite current data - requires explicit confirmation

## Output

The skill will provide:
- Operation status (success/failure)
- Number of migrations applied/rolled back
- Database statistics after operation
- Any warnings or errors encountered
- Verification of operation success

## Verification steps

After running this skill, verify:
1. Database schema matches expected version
2. All tables exist with correct structure
3. Foreign key constraints are valid
4. Indexes are created correctly
5. Sample data exists (if seeded)
6. No orphaned records
7. Application can connect to database successfully

## Maintenance recommendations

- Run migrations after every schema change
- Create backups before major schema changes
- Run integrity checks weekly
- Seed database with realistic test data for development
- Keep migration history in version control
