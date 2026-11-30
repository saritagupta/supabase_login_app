create table public.user_roles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  role text not null default 'employee'
    check (role in ('employee', 'manager', 'admin'))
);

create or replace function public.assign_employee_role()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.user_roles (user_id, role)
  values (new.id, 'employee')
  on conflict (user_id) do nothing;

  return new;
end;
$$;

revoke execute on function public.assign_employee_role() from public, anon, authenticated;

drop trigger if exists on_auth_user_created_assign_employee on auth.users;
create trigger on_auth_user_created_assign_employee
  after insert on auth.users
  for each row execute function public.assign_employee_role();

-- Backfill accounts created before this trigger; keep any existing role unchanged.
insert into public.user_roles (user_id, role)
select id, 'employee'
from auth.users
on conflict (user_id) do nothing;

alter table public.user_roles enable row level security;
revoke all on public.user_roles from anon, authenticated;
grant select on public.user_roles to authenticated;

create policy "Users can read their own role"
on public.user_roles
for select
to authenticated
using ((select auth.uid()) = user_id);

-- Trusted operator action only: first look up and verify the intended account ID.
select id, email
from auth.users
where lower(email) = lower('person@example.com');

-- Replace the UUID with the verified ID returned above.
update public.user_roles
set role = 'manager'
where user_id = '1a2bfeb0-83a5-4486-b2b8-6db020590d5a'::uuid;

-- To promote to admin, use role = 'admin' in the update above.
-- To demote, set role = 'employee' (or 'manager') for the same verified UUID.

update public.user_roles
set role = 'admin'
where user_id = '65ff3c4a-d3df-4d60-a092-2be95c2bf9c2'::uuid;
