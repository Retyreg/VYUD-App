	// Pre-baked realistic demo cases (RU + EN), no backend auth required.
	type Niche = 'coach' | 'founder' | 'services';
	type Model = 'claude' | 'gpt4o' | 'gemini' | 'llama';
	type Channel = 'telegram' | 'linkedin' | 'instagram';

	const NICHES = [
		{ id: 'coach', ru: 'Эксперт / Коуч', en: 'Expert / Coach' },
		{ id: 'founder', ru: 'IT-фаундер', en: 'Tech Founder' },
		{ id: 'services', ru: 'Бизнес / Услуги', en: 'Service Business' }
	];
	const MODELS = [
		{ id: 'claude', label: 'Claude 3.5 Sonnet', tone: 'Nuanced · narrative' },
		{ id: 'gpt4o', label: 'GPT-4o', tone: 'Structured · punchy' },
		{ id: 'gemini', label: 'Gemini Flash', tone: 'Fast · visual-first' },
		{ id: 'llama', label: 'Llama 3.3', tone: 'Direct · concise' }
	];
	const CHANNELS = [
		{ id: 'telegram', label: 'Telegram', color: 'bg-sky-400' },
		{ id: 'linkedin', label: 'LinkedIn', color: 'bg-blue-500' },
		{ id: 'instagram', label: 'Instagram', color: 'bg-pink-500' }
	];

	interface DemoPost {
		title: string;
		body: string;
		slots: { time: string; channel: Channel; label: string; likes: string }[];
	}

	const POSTS: Record<'ru' | 'en', Record<Niche, Record<Model, DemoPost>>> = {
		ru: {
			coach: {
				claude: {
					title: 'Почему ваши посты не читают',
					body: 'Я провожу 6 консультаций в неделю и вижу одну и ту же ошибку: эксперт пишет о процессе, а не о результате клиента.\n\nЛюди не покупают методологию. Они покупают версию себя «после».\n\nПопробуйте сегодня: возьмите последний пост и посчитайте — сколько в нём предложений про вас, и сколько про читателя. Пришлите цифру в комментарии — разберём вместе. 👇',
					slots: [
						{ time: 'Пн · 10:00', channel: 'telegram', label: 'Пн · 10:00', likes: '1 240 просм.' },
						{ time: 'Ср · 09:30', channel: 'linkedin', label: 'Ср · 09:30', likes: '342 реакций' },
						{ time: 'Чт · 19:00', channel: 'instagram', label: 'Чт · 19:00', likes: '860 охват' }
					]
				},
				gpt4o: {
					title: '3 ошибки эксперта в контенте',
					body: 'Работаю с экспертами 4 года. Три ошибки повторяются у 90%:\n\n1. Пост о себе, а не о клиенте.\n2. Ноль конкретики — «помогу изменить жизнь».\n3. Нет CTA — читатель уходит молча.\n\nЧек на 5 минут: откройте 3 последних поста, найдите в каждом имя клиента и цифру результата. Не нашли — я знаю, как это чинить. Сохраните пост и попробуйте.',
					slots: [
						{ time: 'Пн · 10:00', channel: 'telegram', label: 'Пн · 10:00', likes: '1 240 просм.' },
						{ time: 'Ср · 09:30', channel: 'linkedin', label: 'Ср · 09:30', likes: '342 реакций' },
						{ time: 'Пт · 19:00', channel: 'instagram', label: 'Пт · 19:00', likes: '860 охват' }
					]
				},
				gemini: {
					title: 'Контент-план коуча на месяц за вечер',
					body: 'План прост:\n\n• 4 поста «ошибка → решение»\n• 4 кейса «было → стало»\n• 4 формата «вопрос → мой ответ»\n• 4 личных истории\n\nЭто 16 готовых слотов. Каждую неделю — один день написания, остальное делает очередь автопостинга.\n\nСохраните структуру — и ваш календарь перестанет быть пустым.',
					slots: [
						{ time: 'Вт · 10:00', channel: 'telegram', label: 'Вт · 10:00', likes: '1 240 просм.' },
						{ time: 'Чт · 09:30', channel: 'linkedin', label: 'Чт · 09:30', likes: '342 реакций' },
						{ time: 'Сб · 12:00', channel: 'instagram', label: 'Сб · 12:00', likes: '860 охват' }
					]
				},
				llama: {
					title: 'Честный разбор: почему «продающий» пост не продаёт',
					body: 'Прямо скажу: длинные «продающие» посты не работают. Работает короткий формат:\n\n— боль клиента в первой строке;\n— одно решение;\n— один шаг.\n\n7 строк. 40 секунд. Больше конверсий, чем у лонгрида на 3000 знаков.',
					slots: [
						{ time: 'Пн · 10:00', channel: 'telegram', label: 'Пн · 10:00', likes: '1 240 просм.' },
						{ time: 'Ср · 09:30', channel: 'linkedin', label: 'Ср · 09:30', likes: '342 реакций' },
						{ time: 'Чт · 19:00', channel: 'instagram', label: 'Чт · 19:00', likes: '860 охват' }
					]
				}
			},
			founder: {
				claude: {
					title: 'Что я понял, когда наш первый клиент отказался',
					body: 'Мы девять месяцев пилили продукт. Показали клиенту — «интересно, но не сейчас».\n\nТогда я перестал строить и начал продавать черновик: одна страница, один сценарий, одна цена.\n\nЧерез две недели — первый контракт. Вывод простой: рынок платит не за инженерное совершенство, а за снятую боль. Стройте на диалоге, а не на гипотезах.',
					slots: [
						{ time: 'Пн · 09:00', channel: 'linkedin', label: 'Пн · 09:00', likes: '512 реакций' },
						{ time: 'Ср · 12:00', channel: 'telegram', label: 'Ср · 12:00', likes: '2 100 просм.' },
						{ time: 'Пт · 18:00', channel: 'instagram', label: 'Пт · 18:00', likes: '940 охват' }
					]
				},
				gpt4o: {
					title: 'MVP за 3 недели: чек-лист фаундера',
					body: 'Как мы выкатили MVP за 21 день:\n\n1. День 1–3: один пользовательский сценарий.\n2. День 4–10: только ядро, без админки.\n3. День 11–14: ручной онбординг первых 10 клиентов.\n4. День 15–21: метрика retention, а не фичи.\n\nГлавный фильтр каждого решения: «приближает ли это нас к первой оплате?» Всё остальное — потом.',
					slots: [
						{ time: 'Пн · 09:00', channel: 'linkedin', label: 'Пн · 09:00', likes: '512 реакций' },
						{ time: 'Ср · 12:00', channel: 'telegram', label: 'Ср · 12:00', likes: '2 100 просм.' },
						{ time: 'Пт · 18:00', channel: 'instagram', label: 'Пт · 18:00', likes: '940 охват' }
					]
				},
				gemini: {
					title: 'Демо-день вместо роадмапа',
					body: 'Мы отменили роадмап и ввели демо-день: каждую пятницу команда показывает работающий билд.\n\nЧто изменилось:\n• фичи нарезаются на живые куски;\n• продажи видят прогресс каждый день;\n• демо — это и есть маркетинг.\n\nКлип с демо уходит в соцсети в тот же вечер. Контент и продукт едут в одной повозке.',
					slots: [
						{ time: 'Вт · 09:00', channel: 'linkedin', label: 'Вт · 09:00', likes: '512 реакций' },
						{ time: 'Чт · 12:00', channel: 'telegram', label: 'Чт · 12:00', likes: '2 100 просм.' },
						{ time: 'Сб · 11:00', channel: 'instagram', label: 'Сб · 11:00', likes: '940 охват' }
					]
				},
				llama: {
					title: 'Коротко: почему не надо искать второго со-фаундера',
					body: 'Спрашивают часто. Отвечаю коротко:\n\n— Второй со-фаундер не заменит продажи.\n— Продажи не заменит продукт.\n— Ищите клиентов, а не партнёров.\n\nКогда появятся 10 платящих, вопросы про «синергию» отпадут сами.',
					slots: [
						{ time: 'Пн · 09:00', channel: 'linkedin', label: 'Пн · 09:00', likes: '512 реакций' },
						{ time: 'Ср · 12:00', channel: 'telegram', label: 'Ср · 12:00', likes: '2 100 просм.' },
						{ time: 'Пт · 18:00', channel: 'instagram', label: 'Пт · 18:00', likes: '940 охват' }
					]
				}
			},
			services: {
				claude: {
					title: 'Как салон увеличил запись из соцсетей в 3 раза',
					body: 'Салону из Алматы мы переписали контент за месяц.\n\nБыло: репосты прайса. Стало: истории мастеров, «до/после», ответы на реальные вопросы клиентов.\n\nРезультат: заявки из Instagram выросли в 3 раза, а администратор перестал отвечать на одни и те же вопросы — их закрыл контент.\n\nЛюди записываются туда, где им понятно и тепло.',
					slots: [
						{ time: 'Вт · 11:00', channel: 'instagram', label: 'Вт · 11:00', likes: '1 480 охват' },
						{ time: 'Чт · 18:00', channel: 'telegram', label: 'Чт · 18:00', likes: '980 просм.' },
						{ time: 'Сб · 12:00', channel: 'linkedin', label: 'Сб · 12:00', likes: '230 реакций' }
					]
				},
				gpt4o: {
					title: '5 тем, которые приводят клиентов в сервисный бизнес',
					body: 'Контент-план для салона, студии или клиники на месяц:\n\n1. Кейс «было → стало».\n2. Ответ на частый вопрос клиента.\n3. Ошибки, которые дорого обходятся.\n4. День из жизни команды.\n5. Срочная причина прийти сейчас.\n\nКаждый слот = 15 минут на написание с AI-черновиком. Публикация — по расписанию, без ручного постинга.',
					slots: [
						{ time: 'Вт · 11:00', channel: 'instagram', label: 'Вт · 11:00', likes: '1 480 охват' },
						{ time: 'Чт · 18:00', channel: 'telegram', label: 'Чт · 18:00', likes: '980 просм.' },
						{ time: 'Сб · 12:00', channel: 'linkedin', label: 'Сб · 12:00', likes: '230 реакций' }
					]
				},
				gemini: {
					title: 'Визуал решает: как мы упакывали студию',
					body: 'У студии интерьеров был сильный продукт и слабая лента. Что сделали:\n\n• единый свет в съёмке;\n• шаблоны каруселей в фирменном стиле;\n• подписи в одном тоне.\n\nОхват вырос в 2,4 раза, лиды — на 60%. Красиво + системно = заявки.',
					slots: [
						{ time: 'Ср · 11:00', channel: 'instagram', label: 'Ср · 11:00', likes: '1 480 охват' },
						{ time: 'Пт · 18:00', channel: 'telegram', label: 'Пт · 18:00', likes: '980 просм.' },
						{ time: 'Вс · 12:00', channel: 'linkedin', label: 'Вс · 12:00', likes: '230 реакций' }
					]
				},
				llama: {
					title: 'Короткий ответ: сколько постов нужно малому бизнесу',
					body: 'Частый вопрос. Отвечаю честно:\n\n— 3 поста в неделю достаточно.\n— Если они про клиента, а не про вас.\n— Регулярность важнее объёма.\n\nПоставьте очередь на месяц и не думайте о постах каждый день.',
					slots: [
						{ time: 'Вт · 11:00', channel: 'instagram', label: 'Вт · 11:00', likes: '1 480 охват' },
						{ time: 'Чт · 18:00', channel: 'telegram', label: 'Чт · 18:00', likes: '980 просм.' },
						{ time: 'Сб · 12:00', channel: 'linkedin', label: 'Сб · 12:00', likes: '230 реакций' }
					]
				}
			}
		},
		en: {
			coach: {
				claude: {
					title: 'Why nobody reads your posts',
					body: 'I run six consulting sessions a week and see the same mistake: experts write about their process, not the client\'s outcome.\n\nPeople don\'t buy methodology. They buy a vision of themselves "after".\n\nTry this today: take your latest post and count how many sentences are about you — and how many are about the reader. Drop the number in the comments, let\'s break it down. 👇',
					slots: [
						{ time: 'Mon · 10:00', channel: 'telegram', label: 'Mon · 10:00', likes: '1,240 views' },
						{ time: 'Wed · 09:30', channel: 'linkedin', label: 'Wed · 09:30', likes: '342 reactions' },
						{ time: 'Thu · 19:00', channel: 'instagram', label: 'Thu · 19:00', likes: '860 reach' }
					]
				},
				gpt4o: {
					title: '3 content mistakes experts keep making',
					body: 'Four years of working with experts, three mistakes repeat in 90% of cases:\n\n1. The post is about the author, not the client.\n2. Zero specifics — "I will change your life".\n3. No CTA — the reader leaves silently.\n\nA 5-minute check: open your last 3 posts, find a client name and a result number in each. Didn\'t find them? Here is how to fix that. Save this post.',
					slots: [
						{ time: 'Mon · 10:00', channel: 'telegram', label: 'Mon · 10:00', likes: '1,240 views' },
						{ time: 'Wed · 09:30', channel: 'linkedin', label: 'Wed · 09:30', likes: '342 reactions' },
						{ time: 'Fri · 19:00', channel: 'instagram', label: 'Fri · 19:00', likes: '860 reach' }
					]
				},
				gemini: {
					title: 'A coach\'s monthly content plan in one evening',
					body: 'Simple blueprint:\n\n• 4 posts: mistake → fix\n• 4 cases: before → after\n• 4 formats: question → my answer\n• 4 personal stories\n\nThat\'s 16 filled slots. Write one day a week — the auto-publishing queue does the rest.\n\nSave the structure and your calendar will never be empty again.',
					slots: [
						{ time: 'Tue · 10:00', channel: 'telegram', label: 'Tue · 10:00', likes: '1,240 views' },
						{ time: 'Thu · 09:30', channel: 'linkedin', label: 'Thu · 09:30', likes: '342 reactions' },
						{ time: 'Sat · 12:00', channel: 'instagram', label: 'Sat · 12:00', likes: '860 reach' }
					]
				},
				llama: {
					title: 'Honest take: why your "selling" post doesn\'t sell',
					body: 'Straight talk: long selling posts don\'t work. This does:\n\n— the client\'s pain in line one;\n— one solution;\n— one next step.\n\n7 lines. 40 seconds. More conversions than a 3,000-character essay.',
					slots: [
						{ time: 'Mon · 10:00', channel: 'telegram', label: 'Mon · 10:00', likes: '1,240 views' },
						{ time: 'Wed · 09:30', channel: 'linkedin', label: 'Wed · 09:30', likes: '342 reactions' },
						{ time: 'Thu · 19:00', channel: 'instagram', label: 'Thu · 19:00', likes: '860 reach' }
					]
				}
			},
			founder: {
				claude: {
					title: 'What I learned when our first client walked away',
					body: 'We polished the product for nine months. Showed it to a client — "interesting, but not now".\n\nSo I stopped building and started selling a draft: one page, one flow, one price.\n\nTwo weeks later — our first contract. The lesson: markets pay for removed pain, not engineering perfection. Build on dialogue, not on hypotheses.',
					slots: [
						{ time: 'Mon · 09:00', channel: 'linkedin', label: 'Mon · 09:00', likes: '512 reactions' },
						{ time: 'Wed · 12:00', channel: 'telegram', label: 'Wed · 12:00', likes: '2,100 views' },
						{ time: 'Fri · 18:00', channel: 'instagram', label: 'Fri · 18:00', likes: '940 reach' }
					]
				},
				gpt4o: {
					title: 'MVP in 3 weeks: a founder\'s checklist',
					body: 'How we shipped an MVP in 21 days:\n\n1. Days 1–3: one user flow, nothing else.\n2. Days 4–10: core only, no admin panel.\n3. Days 11–14: manual onboarding for the first 10 customers.\n4. Days 15–21: retention metrics, not features.\n\nThe filter for every decision: "does this get us closer to the first payment?" Everything else can wait.',
					slots: [
						{ time: 'Mon · 09:00', channel: 'linkedin', label: 'Mon · 09:00', likes: '512 reactions' },
						{ time: 'Wed · 12:00', channel: 'telegram', label: 'Wed · 12:00', likes: '2,100 views' },
						{ time: 'Fri · 18:00', channel: 'instagram', label: 'Fri · 18:00', likes: '940 reach' }
					]
				},
				gemini: {
					title: 'Demo day instead of a roadmap',
					body: 'We killed the roadmap and introduced demo day: every Friday the team ships a working build.\n\nWhat changed:\n• features get sliced into live chunks;\n• sales see progress daily;\n• the demo itself becomes marketing.\n\nThe demo clip goes to socials the same evening. Product and content pull the same cart.',
					slots: [
						{ time: 'Tue · 09:00', channel: 'linkedin', label: 'Tue · 09:00', likes: '512 reactions' },
						{ time: 'Thu · 12:00', channel: 'telegram', label: 'Thu · 12:00', likes: '2,100 views' },
						{ time: 'Sat · 11:00', channel: 'instagram', label: 'Sat · 11:00', likes: '940 reach' }
					]
				},
				llama: {
					title: 'Short answer: you don\'t need a second co-founder',
					body: 'Asked often, answered briefly:\n\n— A second co-founder won\'t fix your sales.\n— A product won\'t fix your sales either.\n— Go find customers, not partners.\n\nOnce 10 paying clients show up, the "synergy" talk disappears on its own.',
					slots: [
						{ time: 'Mon · 09:00', channel: 'linkedin', label: 'Mon · 09:00', likes: '512 reactions' },
						{ time: 'Wed · 12:00', channel: 'telegram', label: 'Wed · 12:00', likes: '2,100 views' },
						{ time: 'Fri · 18:00', channel: 'instagram', label: 'Fri · 18:00', likes: '940 reach' }
					]
				}
			},
			services: {
				claude: {
					title: 'How a salon tripled bookings from socials',
					body: 'A salon in Almaty let us rebuild its content for one month.\n\nBefore: price-list reposts. After: stylist stories, before/after shots, answers to real client questions.\n\nResult: Instagram inquiries tripled and the front desk stopped answering the same questions — content closed them first.\n\nPeople book where it feels clear and human.',
					slots: [
						{ time: 'Tue · 11:00', channel: 'instagram', label: 'Tue · 11:00', likes: '1,480 reach' },
						{ time: 'Thu · 18:00', channel: 'telegram', label: 'Thu · 18:00', likes: '980 views' },
						{ time: 'Sat · 12:00', channel: 'linkedin', label: 'Sat · 12:00', likes: '230 reactions' }
					]
				},
				gpt4o: {
					title: '5 topics that bring clients to service businesses',
					body: 'A monthly content plan for salons, studios and clinics:\n\n1. Case: before → after.\n2. Answer to a frequent client question.\n3. Costly mistakes to avoid.\n4. A day in the life of the team.\n5. One timely reason to book now.\n\nEach slot takes 15 minutes with an AI draft. Publishing runs on schedule — no manual posting.',
					slots: [
						{ time: 'Tue · 11:00', channel: 'instagram', label: 'Tue · 11:00', likes: '1,480 reach' },
						{ time: 'Thu · 18:00', channel: 'telegram', label: 'Thu · 18:00', likes: '980 views' },
						{ time: 'Sat · 12:00', channel: 'linkedin', label: 'Sat · 12:00', likes: '230 reactions' }
					]
				},
				gemini: {
					title: 'Visuals decide: how we rebranded a studio feed',
					body: 'An interior studio had a great product and a weak feed. What we did:\n\n• consistent lighting;\n• branded carousel templates;\n• one voice for all captions.\n\nReach grew 2.4x, leads up 60%. Beautiful + systematic = inquiries.',
					slots: [
						{ time: 'Wed · 11:00', channel: 'instagram', label: 'Wed · 11:00', likes: '1,480 reach' },
						{ time: 'Fri · 18:00', channel: 'telegram', label: 'Fri · 18:00', likes: '980 views' },
						{ time: 'Sun · 12:00', channel: 'linkedin', label: 'Sun · 12:00', likes: '230 reactions' }
					]
				},
				llama: {
					title: 'Short answer: how much should a small business post',
					body: 'Common question, honest answer:\n\n— 3 posts a week is enough.\n— If they are about the client, not you.\n— Consistency beats volume.\n\nQueue up a month of posts and stop thinking about content daily.',
					slots: [
						{ time: 'Tue · 11:00', channel: 'instagram', label: 'Tue · 11:00', likes: '1,480 reach' },
						{ time: 'Thu · 18:00', channel: 'telegram', label: 'Thu · 18:00', likes: '980 views' },
						{ time: 'Sat · 12:00', channel: 'linkedin', label: 'Sat · 12:00', likes: '230 reactions' }
					]
				}
			}
		}
	};

	export { NICHES, MODELS, CHANNELS, POSTS };
	export type { Niche, Model, Channel, DemoPost };
