-- 003_question_usage.sql — история заданных вопросов для /mock и утреннего дрилла.
-- Применять к Supabase VyudAI, схема speech. Идемпотентно, выполнять одной транзакцией.
--
-- Зачем: до этой миграции истории не было вообще, вопрос выбирался случайно из
-- банка в 20 штук. По факту на 44 дриллах — 24 повтора, минимальный интервал 2 дня.

SET search_path = speech, public;

BEGIN;

CREATE TABLE IF NOT EXISTS speech.question_usage (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id       bigint NOT NULL REFERENCES speech.users(telegram_id),
    mode          text   NOT NULL CHECK (mode IN ('mock', 'drill', 'exam')),
    question_id   text   NOT NULL,
    question_text text   NOT NULL,
    competency    text   NOT NULL,
    cycle         int    NOT NULL DEFAULT 1,
    session_id    bigint REFERENCES speech.sessions(id) ON DELETE SET NULL,
    used_at       timestamptz NOT NULL DEFAULT now()
);

-- Ключ ротации: внутри одного цикла вопрос пользователю не повторяется.
CREATE UNIQUE INDEX IF NOT EXISTS question_usage_uq
    ON speech.question_usage (user_id, mode, question_id, cycle);

CREATE INDEX IF NOT EXISTS question_usage_lookup_idx
    ON speech.question_usage (user_id, mode, cycle);

-- Бэкфилл из daily_drill: без него бот начнёт первый цикл с чистого листа и
-- сможет выдать вопрос, который был вчера. Берём последнее вхождение каждого
-- вопроса и кладём в цикл 1 — 20 старых закрыты, 40 новых свободны.
--
-- Сидим обе моды: /mock тянет из того же банка, и вопросы из дрилла для него
-- тоже «недавно заданные».
WITH bank (question_id, competency, question_text) AS (
  VALUES
    ('mock.self_intro.01', 'self_intro', 'Tell me about yourself and your background in product management.'),
    ('mock.self_intro.02', 'self_intro', 'Walk me through a product you shipped end-to-end. What was your role?'),
    ('mock.managing_up.01', 'managing_up', 'Tell me about managing up: how do you keep founders/executives aligned?'),
    ('mock.conflict.01', 'conflict', 'Describe a conflict with a stakeholder and how you resolved it.'),
    ('mock.prioritization.01', 'prioritization', 'How do you prioritize a roadmap when everything feels urgent?'),
    ('mock.prioritization.02', 'prioritization', 'What''s your framework for deciding build vs buy vs partner?'),
    ('mock.execution.01', 'execution', 'How do you work with engineers when estimates keep slipping?'),
    ('mock.failure.01', 'failure', 'Tell me about a product decision you got wrong. What did you learn?'),
    ('mock.failure.02', 'failure', 'Tell me about a time you had to kill a feature or a project. How did you decide?'),
    ('mock.discovery.01', 'discovery', 'Describe how you validated demand before building something.'),
    ('mock.pricing.01', 'pricing', 'Describe your approach to pricing a new SaaS product.'),
    ('mock.monetization.01', 'monetization', 'How would you monetize a free tool with 100k monthly users?'),
    ('mock.growth.01', 'growth', 'How would you reduce churn in an EdTech subscription product?'),
    ('mock.onboarding.01', 'onboarding', 'How would you design an onboarding flow for a B2B fintech API?'),
    ('mock.ai_domain.01', 'ai_domain', 'Explain a complex AI concept (e.g. RAG or fine-tuning) to a non-technical CEO.'),
    ('mock.ai_domain.02', 'ai_domain', 'Where do you see AI products creating real defensible value?'),
    ('mock.fintech_domain.01', 'fintech_domain', 'What fintech regulation or constraint has shaped a product you worked on?'),
    ('mock.pitch.01', 'pitch', 'Pitch me your current startup in two minutes.'),
    ('mock.onboarding_90d.01', 'onboarding_90d', 'What would you do in your first 90 days as a PM at our company?'),
    ('mock.tradeoffs.01', 'tradeoffs', 'Tell me about the hardest trade-off you made under a deadline.'),
    ('mock.self_intro.03', 'self_intro', 'Why product management, and why this company?'),
    ('mock.self_intro.04', 'self_intro', 'What''s the achievement you''re proudest of, and why that one?'),
    ('mock.managing_up.02', 'managing_up', 'Your CEO overrides a decision your data supports. What do you do?'),
    ('mock.managing_up.03', 'managing_up', 'How do you say no to a founder without losing the relationship?'),
    ('mock.managing_up.04', 'managing_up', 'How do you keep executives informed without drowning them in updates?'),
    ('mock.conflict.02', 'conflict', 'Engineering and design disagree on scope and both escalate to you. Walk me through it.'),
    ('mock.conflict.03', 'conflict', 'Tell me about the hardest piece of feedback you''ve received. What changed after?'),
    ('mock.stakeholders.01', 'stakeholders', 'How do you align three teams with conflicting incentives on one roadmap?'),
    ('mock.stakeholders.02', 'stakeholders', 'A key customer demands a feature that breaks your strategy. How do you handle it?'),
    ('mock.prioritization.03', 'prioritization', 'Half your quarter is gone and you''re behind. What gets cut and how do you communicate it?'),
    ('mock.prioritization.04', 'prioritization', 'How do you handle scope creep once a project is already in flight?'),
    ('mock.prioritization.05', 'prioritization', 'How do you decide between paying down tech debt and shipping a new feature?'),
    ('mock.execution.02', 'execution', 'A launch slips by a month a week before the date. What''s your next move?'),
    ('mock.execution.03', 'execution', 'How do you run a launch across engineering, marketing and support?'),
    ('mock.execution.04', 'execution', 'What does your weekly operating rhythm look like with your team?'),
    ('mock.metrics.01', 'metrics', 'What''s your north star metric and why that one over the alternatives?'),
    ('mock.metrics.02', 'metrics', 'Activation is up but retention is flat. How do you diagnose it?'),
    ('mock.metrics.03', 'metrics', 'How do you tell a real signal from noise in an A/B test?'),
    ('mock.metrics.04', 'metrics', 'How do you measure success for a feature that ships to only 2% of users?'),
    ('mock.discovery.02', 'discovery', 'How do you run customer interviews without leading the witness?'),
    ('mock.discovery.03', 'discovery', 'How do you decide when you''ve done enough research to start building?'),
    ('mock.discovery.04', 'discovery', 'Tell me about a time user research changed your mind about a product.'),
    ('mock.strategy.01', 'strategy', 'How would you decide which market to enter next?'),
    ('mock.strategy.02', 'strategy', 'What makes a product defensible when competitors can copy features in a month?'),
    ('mock.strategy.03', 'strategy', 'How do you think about build vs. platform risk when your product sits on someone else''s API?'),
    ('mock.pricing.02', 'pricing', 'How would you price an AI feature whose unit costs scale with usage?'),
    ('mock.pricing.03', 'pricing', 'When would you raise prices on existing customers, and how?'),
    ('mock.monetization.02', 'monetization', 'Freemium or trial for a B2B tool with a long sales cycle? Argue your case.'),
    ('mock.growth.02', 'growth', 'Where would you look first if signups are flat for three months?'),
    ('mock.growth.03', 'growth', 'How do you grow a product in a market where you have no brand?'),
    ('mock.ai_domain.03', 'ai_domain', 'How do you evaluate whether an LLM feature is actually good enough to ship?'),
    ('mock.ai_domain.04', 'ai_domain', 'How would you handle a model that''s right 90% of the time in a workflow that needs 99%?'),
    ('mock.fintech_domain.02', 'fintech_domain', 'How would you design a payments flow that has to work with an unreliable provider?'),
    ('mock.hiring.01', 'hiring', 'How do you hire your first two product people as a founder?'),
    ('mock.hiring.02', 'hiring', 'How do you handle an underperformer on a small team?'),
    ('mock.leadership.01', 'leadership', 'How do you keep a team motivated through a quarter with no shipped wins?'),
    ('mock.leadership.02', 'leadership', 'What do you delegate first when you''re overloaded, and what never?'),
    ('mock.incident.01', 'incident', 'Production is down and customers are tweeting. Walk me through your first hour.'),
    ('mock.incident.02', 'incident', 'A postmortem shows the same root cause as three months ago. What do you change?'),
    ('mock.tradeoffs.02', 'tradeoffs', 'When is it right to ship something you know is not good enough yet?')
), last_seen AS (
  SELECT DISTINCT ON (d.user_id, d.question)
         d.user_id, d.question, d.drill_date
    FROM speech.daily_drill d
   WHERE d.question IS NOT NULL
   ORDER BY d.user_id, d.question, d.drill_date DESC
)
INSERT INTO speech.question_usage
       (user_id, mode, question_id, question_text, competency, cycle, used_at)
SELECT ls.user_id, m.mode, b.question_id, b.question_text, b.competency, 1,
       ls.drill_date::timestamptz
  FROM last_seen ls
  JOIN bank b ON b.question_text = ls.question
 CROSS JOIN (VALUES ('drill'), ('mock')) AS m(mode)
ON CONFLICT (user_id, mode, question_id, cycle) DO NOTHING;

COMMIT;

-- Проверка после применения:
--   SELECT mode, cycle, count(*) FROM speech.question_usage GROUP BY 1, 2 ORDER BY 1, 2;
--   ожидаем по 20 строк в mode='drill' и mode='mock', все в цикле 1.
