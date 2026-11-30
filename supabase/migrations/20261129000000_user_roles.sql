create table if not exists public.user_roles (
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

insert into public.user_roles (user_id, role)
select id, 'employee'
from auth.users
on conflict (user_id) do nothing;

alter table public.user_roles enable row level security;
revoke all on public.user_roles from anon, authenticated;
grant select on public.user_roles to authenticated;

drop policy if exists "Users can read their own role" on public.user_roles;
create policy "Users can read their own role"
on public.user_roles
for select
to authenticated
using ((select auth.uid()) = user_id);