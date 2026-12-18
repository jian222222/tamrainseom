-- 탐라in섬 · Supabase 데이터 구조와 접근 규칙 [5일차 반영]
-- Supabase 관리 화면 > SQL Editor에 붙여 넣고 실행해요. (관리자용 키는 쓰지 않아요)
--
-- 가입·로그인: Supabase Auth가 맡아요. 아이디는 '아이디@tamrainseom.local' 모양의 가짜 이메일로 바꿔서 넘기고,
--             비밀번호는 Supabase가 bcrypt 해시로 auth.users에 저장해요 (되돌릴 수 없어요). 우리 표에는 비밀번호가 없어요.
-- 접근 규칙: 모든 표에 RLS를 켜고, 로그인한 사람(auth.uid())의 줄만 보고·만들고·지울 수 있어요.

-- 1. 회원: 아이디를 보여 주기 위한 표 (가입할 때 자동으로 한 줄 생겨요)
create table if not exists public.profiles (
  user_id  uuid primary key references auth.users(id) on delete cascade,
  username text not null unique check (username ~ '^[a-z0-9]{4,20}$'),
  created  date not null default ((now() at time zone 'Asia/Seoul')::date)
);

-- 2. 도장 기록
create table if not exists public.stamps (
  record_id uuid primary key default gen_random_uuid(),
  seq       bigint generated always as identity,          -- 받은 순서 (정렬용 번호, 시각이 아니에요)
  user_id   uuid not null default auth.uid() references auth.users(id) on delete cascade,
  island    text not null default '#01 추자도' check (island = '#01 추자도'),
  place     text not null check (place in ('나바론 절벽', '신양항(하추자) 올레길 스탬프', '최영 장군 사당')),
  kind      text not null check (kind in ('체험', '진짜')),
  date      date not null default ((now() at time zone 'Asia/Seoul')::date),
  count     int  not null check (count between 1 and 3),
  say       text not null default '' check (char_length(say) <= 80)
);
create index if not exists stamps_user_idx on public.stamps (user_id, seq desc);

-- 3. 가입하면 profiles에 한 줄 만들기 (아이디는 가입할 때 넘긴 username)
create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = '' as $$
begin
  insert into public.profiles (user_id, username) values (new.id, new.raw_user_meta_data ->> 'username');
  return new;
end $$;
drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users
  for each row execute function public.handle_new_user();

-- 4. 접근 규칙 (RLS)
alter table public.profiles enable row level security;
alter table public.stamps   enable row level security;

drop policy if exists "내 프로필만 보기" on public.profiles;
create policy "내 프로필만 보기" on public.profiles for select to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists "내 도장만 보기" on public.stamps;
create policy "내 도장만 보기" on public.stamps for select to authenticated
  using ((select auth.uid()) = user_id);
drop policy if exists "내 이름으로만 남기기" on public.stamps;
create policy "내 이름으로만 남기기" on public.stamps for insert to authenticated
  with check ((select auth.uid()) = user_id);
drop policy if exists "내 도장만 지우기" on public.stamps;
create policy "내 도장만 지우기" on public.stamps for delete to authenticated
  using ((select auth.uid()) = user_id);
-- 고치기(update) 규칙은 만들지 않아요 → 아무도 고칠 수 없어요.

-- 5. 데이터 API 권한: 로그인한 사람만, 필요한 것만
revoke all on public.profiles, public.stamps from anon, authenticated;
grant select on public.profiles to authenticated;
grant select, insert, delete on public.stamps to authenticated;
revoke execute on function public.handle_new_user() from public, anon, authenticated;
