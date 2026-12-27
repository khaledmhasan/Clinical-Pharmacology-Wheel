-- ============================================================================
-- Global Clinical Pharmacology Education — Supabase Database Setup
-- Author: Dr. Khaled Muhsen Hasan, MD, MS, PhD
-- Run once inside Supabase Dashboard -> SQL Editor -> New Query -> Run
--
-- Tracks:
--   1. Global learner registrations (public.profiles) — live registrant dashboard
--   2. Verified unit exam scores & paid $10 Unit Certificates (public.unit_certificates)
--   3. Automatic FREE Comprehensive Certificate unlock when all 10 units are earned
-- ============================================================================

-- 1. Profiles table (linked 1:1 with Supabase Auth users)
create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text not null,
  email text not null,
  discipline text not null default 'Healthcare Graduate Learner',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 2. Unit exam mastery & paid certificate records (all 10 Certificate Units)
create table if not exists public.unit_certificates (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles(id) on delete cascade,
  unit_id text not null,
  unit_name text not null,
  best_score integer not null check (best_score between 0 and 100),
  passed boolean not null default false,
  paid boolean not null default false,
  stripe_session_id text,
  certificate_code text unique,
  issued_at timestamptz,
  updated_at timestamptz not null default now(),
  unique (user_id, unit_id)
);

-- Partial index for fast paid-certificate & 10/10 comprehensive queries
create index if not exists idx_unit_certificates_paid_user
  on public.unit_certificates (user_id)
  where paid = true;

-- 3. Explicit Data API grants (works even when default table grants are restricted)
grant usage on schema public to authenticated;
grant select, insert, update on public.profiles to authenticated;
grant select, insert, update on public.unit_certificates to authenticated;

-- 4. Enable Row-Level Security (RLS) on all public tables
alter table public.profiles enable row level security;
alter table public.unit_certificates enable row level security;

-- Drop old policies if re-running this script
drop policy if exists "Users view own profile" on public.profiles;
drop policy if exists "Users upsert own profile" on public.profiles;
drop policy if exists "Users update own profile" on public.profiles;

drop policy if exists "Users view own certificates" on public.unit_certificates;
drop policy if exists "Users record own quiz score" on public.unit_certificates;
drop policy if exists "Users update own score" on public.unit_certificates;

-- Profiles RLS policies (scoped strictly to authenticated owner)
create policy "Users view own profile"
  on public.profiles
  for select
  to authenticated
  using ((select auth.uid()) = id);

create policy "Users upsert own profile"
  on public.profiles
  for insert
  to authenticated
  with check ((select auth.uid()) = id);

create policy "Users update own profile"
  on public.profiles
  for update
  to authenticated
  using ((select auth.uid()) = id)
  with check ((select auth.uid()) = id);

-- Unit Certificates RLS policies
-- Learners can read/record their own exam scores, but CANNOT self-mark paid or forge certificate codes
create policy "Users view own certificates"
  on public.unit_certificates
  for select
  to authenticated
  using ((select auth.uid()) = user_id);

create policy "Users record own quiz score"
  on public.unit_certificates
  for insert
  to authenticated
  with check (
    (select auth.uid()) = user_id
    and paid = false
    and stripe_session_id is null
    and certificate_code is null
    and issued_at is null
  );

create policy "Users update own score"
  on public.unit_certificates
  for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check (
    (select auth.uid()) = user_id
    and paid = (select uc.paid from public.unit_certificates uc where uc.id = unit_certificates.id)
    and stripe_session_id is not distinct from (select uc.stripe_session_id from public.unit_certificates uc where uc.id = unit_certificates.id)
    and certificate_code is not distinct from (select uc.certificate_code from public.unit_certificates uc where uc.id = unit_certificates.id)
    and issued_at is not distinct from (select uc.issued_at from public.unit_certificates uc where uc.id = unit_certificates.id)
  );

-- 5. Automatic profile creation trigger inside a private (unexposed) schema
-- Ensures every new Auth sign-up immediately appears in public.profiles
create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

create or replace function private.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles (id, full_name, email, discipline)
  values (
    new.id,
    coalesce(nullif(trim(new.raw_user_meta_data ->> 'full_name'), ''), split_part(coalesce(new.email, 'Learner'), '@', 1)),
    coalesce(new.email, ''),
    coalesce(nullif(trim(new.raw_user_meta_data ->> 'discipline'), ''), 'Healthcare Graduate Learner')
  )
  on conflict (id) do update
    set full_name = excluded.full_name,
        email = excluded.email,
        discipline = excluded.discipline,
        updated_at = now();
  return new;
end;
$$;

revoke all on function private.handle_new_user() from public, anon, authenticated;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function private.handle_new_user();

-- 6. Faculty Analytics Summary View (for Dr. Khaled Muhsen Hasan in Supabase Dashboard)
-- Uses security_invoker = true and revokes access from anon/authenticated so learners cannot query global totals
create or replace view public.faculty_dashboard_summary
with (security_invoker = true) as
select
  (select count(*) from public.profiles) as total_registered_learners,
  (select count(*) from public.unit_certificates where passed = true) as total_units_passed,
  (select count(*) from public.unit_certificates where paid = true) as total_unit_certificates_issued,
  (select count(*) from (
      select user_id
      from public.unit_certificates
      where paid = true
      group by user_id
      having count(*) >= 10
   ) c) as total_free_comprehensive_certificates_earned;

revoke all on public.faculty_dashboard_summary from public, anon, authenticated;
