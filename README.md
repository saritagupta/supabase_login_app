# Supabase Role-Based Login Demo

Roles are stored in the protected `public.user_roles` table:

- **Employee**: dashboard access
- **Manager**: dashboard plus the manager area
- **Admin**: dashboard plus manager and admin areas

New accounts always receive the `employee` role. Signup form values and user-editable metadata do not grant privileges.

## Run locally

1. Start Docker Desktop and run `supabase start`.
2. Apply pending database migrations with `supabase migration up`.
3. Configure `.env` to use the local Supabase API URL and anon key. Do not use a service-role key in the app.
4. Run `python app.py` and open `http://127.0.0.1:5000`.
5. Create an account and sign in. It should have the `employee` role.

To verify the database assignment, run this in the local SQL editor:

```sql
select u.email, r.role
from auth.users u
join public.user_roles r on r.user_id = u.id
where u.email = 'person@example.com';
```

## Trusted role changes

Only a trusted operator should promote or demote users. First find and verify the account ID in `auth.users`, then run an update in the Supabase SQL editor:

```sql
update public.user_roles
set role = 'manager' -- or 'admin'
where user_id = 'VERIFIED-USER-UUID'::uuid;
```

The role table grants authenticated clients read access only to their own row; clients cannot insert or update roles. The same SQL examples are in `supabase/snippets/users_authorization.sql`.

## Verify all three roles

Create and confirm three test accounts, then verify their IDs and roles in the Supabase SQL editor:

```sql
select u.email, u.id, r.role
from auth.users u
join public.user_roles r on r.user_id = u.id
where u.email in ('employee@example.com', 'manager@example.com', 'admin@example.com');
```

Promote only the verified test-user IDs:

```sql
update public.user_roles set role = 'manager' where user_id = 'MANAGER-USER-UUID'::uuid;
update public.user_roles set role = 'admin' where user_id = 'ADMIN-USER-UUID'::uuid;
```

Check that employee cannot access `/manager` or `/admin`, manager can access `/manager` but not `/admin`, and admin can access both. Revert or delete test users after testing. In production, keep email confirmation enabled and configure Supabase SMTP.

## GitHub and Supabase

This workspace is not currently a Git repository. Create or select the GitHub repository, then initialize the local folder on `main`, add the GitHub remote, and push. `.env*`, local Supabase state, and credentials must remain untracked. Connect the hosted Supabase project to this repository in the Supabase Dashboard and review the linked migration workflow; apply the role migration to the production database before deploying the app. Do not commit the database password, access tokens, or service-role key. The Flask app must use only the Supabase anon/publishable key.

## Deploy to Google Cloud Run

The included `.github/workflows/deploy-cloud-run.yml` builds and deploys on pushes to `main`. Before enabling it:

1. Enable Cloud Run, Artifact Registry, IAM Credentials, and Security Token Service APIs; create a Docker Artifact Registry repository.
2. Create a dedicated deployer service account. Grant it `roles/artifactregistry.writer`, `roles/run.admin`, and `roles/iam.serviceAccountUser` on the runtime service account. Configure GitHub Workload Identity Federation with an attribute condition restricted to this repository and the `main` branch, then grant the matching GitHub `principalSet` `roles/iam.workloadIdentityUser` on the deployer service account. Do not use a long-lived service-account key.
3. Create a separate Cloud Run runtime service account and grant it Secret Manager access only to the required secrets.
4. Create Secret Manager secrets named `flask-secret-key`, `supabase-url`, and `supabase-anon-key`. Use a unique random Flask secret and the production Supabase URL and anon/publishable key.
5. Add these GitHub repository variables: `GCP_PROJECT_ID`, `GCP_REGION`, `AR_REPOSITORY`, `CLOUD_RUN_SERVICE`, `GCP_WORKLOAD_IDENTITY_PROVIDER` (full resource name), `GCP_DEPLOYER_SERVICE_ACCOUNT`, and `CLOUD_RUN_RUNTIME_SERVICE_ACCOUNT`.
6. Push to `main`. The workflow sets `APP_ENV=production`; the container binds to Cloud Run's injected port, and credentials are mounted from Secret Manager.

Configure the Supabase Auth site URL and redirect allowlist for the deployed domain, production SMTP, backups, and monitoring. Secure cookies and CSRF protection are enabled. Note that Flask's default session cookie is signed but not encrypted, and this app currently stores Supabase access and refresh tokens in that cookie. Move auth tokens into a shared server-side session store before using this design for sensitive real-user data.
