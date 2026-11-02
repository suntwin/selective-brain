-- Vocabulary: the teacher's word list as a daily, spaced-repetition word trainer.
-- Run once in Supabase -> SQL Editor. Safe to re-run.

-- The family's word bank (loaded by a parent in Parent Hub -> Vocab)
create table if not exists public.vocab_words (
  family_id uuid not null references public.families(id) on delete cascade,
  id text not null,                       -- slug of the word, e.g. 'alleviate'
  word text not null,
  pos text,                               -- part of speech
  definition text not null,
  example text,                           -- original example sentence containing the word
  synonyms jsonb not null default '[]'::jsonb,
  antonyms jsonb not null default '[]'::jsonb,
  hook text,                              -- memory aid / root
  confusable text,                        -- a word often mixed up with it
  priority int not null default 2,        -- 1 = likely in SEHS reading/verbal, 3 = rare
  kid_safe boolean not null default true,
  fix_note text,                          -- what Claude corrected vs the teacher's list
  source_definition text,                 -- the teacher's original wording
  ord int not null,                       -- the order new words are introduced
  active boolean not null default true,
  created_at timestamptz default now(),
  primary key (family_id, id)
);

-- Where she is with each word
create table if not exists public.vocab_progress (
  user_id uuid not null references public.profiles(id) on delete cascade,
  word_id text not null,
  stage int not null default 1,           -- 1 meaning, 2 reverse, 3 sentence, 4 synonym/opposite, 5 spelling, 6 mastered
  next_due date not null default current_date,
  introduced_on date not null default current_date,
  correct int not null default 0,
  wrong int not null default 0,
  lapses int not null default 0,          -- times it slipped back to stage 1
  leech boolean not null default false,   -- 3+ lapses: a tricky word
  last_seen timestamptz,
  created_at timestamptz default now(),
  primary key (user_id, word_id)
);

-- Every answer (for accuracy, streaks and the weekly test)
create table if not exists public.vocab_reviews (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles(id) on delete cascade,
  word_id text not null,
  mode text not null,                     -- learn | meaning | reverse | sentence | synonym | opposite | spell (+ 'test_' prefix)
  correct boolean not null,
  day date not null default current_date,
  created_at timestamptz default now()
);

alter table public.vocab_words enable row level security;
alter table public.vocab_progress enable row level security;
alter table public.vocab_reviews enable row level security;

drop policy if exists vocab_words_select on public.vocab_words;
create policy vocab_words_select on public.vocab_words for select using (family_id = public.my_family());
drop policy if exists vocab_words_write on public.vocab_words;
create policy vocab_words_write on public.vocab_words for all
  using (family_id = public.my_family() and public.is_parent())
  with check (family_id = public.my_family() and public.is_parent());

do $$
declare t text;
begin
  foreach t in array array['vocab_progress','vocab_reviews'] loop
    execute format('drop policy if exists %1$s_select on public.%1$s', t);
    execute format('create policy %1$s_select on public.%1$s for select using (public.in_my_family(user_id))', t);
    execute format('drop policy if exists %1$s_insert on public.%1$s', t);
    execute format('create policy %1$s_insert on public.%1$s for insert with check (user_id = auth.uid())', t);
    execute format('drop policy if exists %1$s_update on public.%1$s', t);
    execute format('create policy %1$s_update on public.%1$s for update using (user_id = auth.uid() or (public.is_parent() and public.in_my_family(user_id)))', t);
    execute format('drop policy if exists %1$s_delete on public.%1$s', t);
    execute format('create policy %1$s_delete on public.%1$s for delete using (user_id = auth.uid() or (public.is_parent() and public.in_my_family(user_id)))', t);
  end loop;
end $$;

create index if not exists idx_vocab_words_ord on public.vocab_words(family_id, ord);
create index if not exists idx_vocab_progress_due on public.vocab_progress(user_id, next_due);
create index if not exists idx_vocab_reviews_user on public.vocab_reviews(user_id, day);
