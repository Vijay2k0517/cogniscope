-- Enable pgvector extension
create extension if not exists vector;

-- Projects Table (Minimal for FK)
create table if not exists projects (
  id bigint primary key generated always as identity,
  title text not null,
  description text,
  owner_id uuid references auth.users(id),
  created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Documents Table (Matches app/models/document.py)
create table if not exists documents (
  id bigint primary key generated always as identity,
  project_id bigint references projects(id) on delete cascade,
  title text not null,
  authors text,
  abstract text,
  publication_year int,
  file_path text,
  file_size bigint,
  uploaded_by uuid references auth.users(id),
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  updated_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Sections Table (for granular editing)
create table if not exists sections (
  id bigint primary key generated always as identity,
  document_id bigint references documents(id) on delete cascade,
  section_type text, -- 'abstract', 'introduction', 'methodology', etc.
  content text,
  section_order int,
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  updated_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Vector Embeddings Table
create table if not exists vector_embeddings (
  id bigint primary key generated always as identity,
  document_id bigint references documents(id) on delete cascade,
  chunk_text text,
  chunk_index int,
  embedding vector(768), -- Gemini embedding dimension
  created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Collaborators Table
create table if not exists collaborators (
  id bigint primary key generated always as identity,
  project_id bigint references projects(id) on delete cascade,
  user_id uuid references auth.users(id),
  role text check (role in ('viewer', 'editor', 'owner')),
  created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Comments Table
create table if not exists comments (
  id bigint primary key generated always as identity,
  document_id bigint references documents(id) on delete cascade,
  user_id uuid references auth.users(id),
  section_id bigint references sections(id),
  content text not null,
  created_at timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Vector Search Function
create or replace function match_documents (
  query_embedding vector(768),
  match_threshold float,
  match_count int,
  filter_project_id bigint
)
returns table (
  id bigint,
  document_id bigint,
  chunk_text text,
  chunk_index int,
  similarity float
)
language plpgsql
as $$
begin
  return query
  select
    v.id,
    v.document_id,
    v.chunk_text,
    v.chunk_index,
    1 - (v.embedding <=> query_embedding) as similarity
  from vector_embeddings v
  join documents d on v.document_id = d.id
  where 1 - (v.embedding <=> query_embedding) > match_threshold
  and d.project_id = filter_project_id
  order by v.embedding <=> query_embedding
  limit match_count;
end;
$$;

-- RLS Policies (Examples)
alter table documents enable row level security;

create policy "Users can view documents in their projects"
on documents for select
using (
  auth.uid() in (
    select user_id from collaborators where project_id = documents.project_id
  )
  or
  exists (select 1 from projects where id = documents.project_id and owner_id = auth.uid())
);
