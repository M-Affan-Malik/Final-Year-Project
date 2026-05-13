CREATE EXTENSION IF NOT EXISTS pgcrypto;

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'question_type') THEN
    CREATE TYPE question_type AS ENUM ('behavioral','technical','screening','custom');
  END IF;
END $$;

CREATE TABLE IF NOT EXISTS users (
  user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  full_name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE,
  company TEXT,
  password_hash TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

CREATE TABLE IF NOT EXISTS jobs (
  job_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  created_by_user_id UUID REFERENCES users(user_id) ON DELETE SET NULL,
  title TEXT NOT NULL,
  description TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_jobs_created_by_user_id ON jobs(created_by_user_id);

CREATE TABLE IF NOT EXISTS candidates (
  candidate_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id UUID NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,
  full_name TEXT NOT NULL,
  email TEXT,
  status TEXT NOT NULL DEFAULT 'invited',
  link_jti TEXT,
  link_expires_at TIMESTAMPTZ,
  interview_attempts INT NOT NULL DEFAULT 0,
  interview_score_json JSONB,
  interview_started_jti TEXT,
  interview_started_at TIMESTAMPTZ,
  resume_text TEXT,
  cv_s3_key TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_candidates_job_id ON candidates(job_id);

CREATE TABLE IF NOT EXISTS questions (
  question_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  job_id UUID NOT NULL REFERENCES jobs(job_id) ON DELETE CASCADE,
  order_index INT NOT NULL,
  prompt TEXT NOT NULL,
  type question_type NOT NULL DEFAULT 'custom',
  time_limit_sec INT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(job_id, order_index)
);

CREATE INDEX IF NOT EXISTS idx_questions_job_id ON questions(job_id);

CREATE TABLE IF NOT EXISTS candidate_questions (
  candidate_question_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  candidate_id UUID NOT NULL REFERENCES candidates(candidate_id) ON DELETE CASCADE,
  question_id UUID REFERENCES questions(question_id) ON DELETE SET NULL,
  attempt_no INT NOT NULL DEFAULT 1,
  order_index INT NOT NULL,
  prompt TEXT NOT NULL,
  type question_type NOT NULL DEFAULT 'custom',
  time_limit_sec INT,
  source TEXT NOT NULL DEFAULT 'llm',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(candidate_id, attempt_no, order_index)
);

CREATE INDEX IF NOT EXISTS idx_candidate_questions_candidate ON candidate_questions(candidate_id);

CREATE TABLE IF NOT EXISTS answers (
  answer_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  candidate_id UUID NOT NULL REFERENCES candidates(candidate_id) ON DELETE CASCADE,
  question_id UUID NOT NULL REFERENCES questions(question_id) ON DELETE CASCADE,
  response_text TEXT,
  response_audio_s3_key TEXT,
  response_video_s3_key TEXT,
  score_json JSONB,
  started_at TIMESTAMPTZ,
  submitted_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE(candidate_id, question_id)
);

CREATE INDEX IF NOT EXISTS idx_answers_candidate ON answers(candidate_id);

CREATE TABLE IF NOT EXISTS cheat_logs (
  cheat_log_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  candidate_id UUID NOT NULL REFERENCES candidates(candidate_id) ON DELETE CASCADE,
  event_type TEXT NOT NULL,
  meta JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_cheat_candidate ON cheat_logs(candidate_id);
