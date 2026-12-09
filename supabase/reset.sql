-- Removes everything created by schema.sql so it can be applied again from scratch.

drop function if exists public.match_documents(extensions.vector, integer, double precision, jsonb);
drop table if exists public.documents;
