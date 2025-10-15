
# Atomic Hak 3.0 — AutoPresentation

![Demo Screenshot](https://i.postimg.cc/W4PpVHcZ/image.png)

**Платформа для автоматической генерации презентаций из документов с использованием AI и микросервисной архитектуры.**

---

## 🚀 Демо и API

- **Демо:** [https://present.ruka.me/](https://present.ruka.me/)
- **Swagger API документация:** [https://api-hak-3.ruka.me/docs](https://api-hak-3.ruka.me/docs)

---


## ✨ Возможности

- **Поддержка форматов:** PDF, DOCX, XLSX, PPTX
- **AI-генерация:** Автоматическое извлечение данных, обобщение и создание слайдов с использованием open-source моделей
- **Умная индексация:** OpenSearch для быстрого семантического поиска по документам
- **Сохранение проектов:** Проекты с TTL, можно продолжить работу после перезагрузки страницы
- **Отслеживание прогресса:** Реальное время для загрузки, индексации и генерации
- **Настраиваемые шаблоны:** Множество тем, гибкие шаблоны слайдов с возможностью редактирования
- **Кастомизация слайдов:** Редактирование списка слайдов, контентных блоков и макетов (списки, колонки, таблицы)
- **Фоновая обработка:** Асинхронные задачи через Redis Queue (RQ)
- **Микросервисная архитектура:** Каждый сервис работает в отдельном контейнере для масштабируемости
- **Форматы экспорта:** Скачивание презентаций в PPTX или PDF
- **Web-интерфейс:** Современный React UI с обновлениями в реальном времени

---

## 📋 Technical Solution Overview

### Этап 1. Загрузка документов
Оператор загружает документы для инвестиционного комитета в форматах **XLSX, DOCX, PPTX, PDF** через веб-интерфейс. Система создает проект с уникальным ID и сохраняет файлы.

### Этап 2. Парсинг и индексация
- **Анализ документов:** Система извлекает текст, таблицы (в формате JSON), изображения
- **Индексация:** Документы разбиваются на чанки и индексируются в OpenSearch с embedding'ами для семантического поиска
- **Структурирование:** Извлеченные данные сохраняются в формате, позволяющем быстро отбирать релевантную информацию для каждого раздела презентации

### Этап 3. Формирование презентации
- **Определение структуры:** На основе тематики проекта система автоматически определяет необходимые разделы презентации
- **Генерация слайдов:** Для каждого раздела предлагается список слайдов с заполненным контентом
- **Наполнение слайдов:** Система генерирует текстовые блоки, таблицы, списки на основе извлеченных данных
- **Редактирование:** Пользователь может редактировать список слайдов, содержимое блоков, выбирать шаблоны (списки, колонки, таблицы)

### Этап 4. Сохранение презентации
Пользователь может скачать готовую презентацию в формате **PPTX** или **PDF**.

---


## 🏗️ Архитектура и микросервисы

Платформа построена как набор слабо связанных микросервисов, каждый из которых работает в Docker:

- **Frontend**: React + Vite SPA (Dockerfile)
- **Backend**: FastAPI API server (Dockerfile)
- **Worker**: RQ worker для фоновых задач (Dockerfile.worker)
- **Redis**: Очередь задач и кэш (официальный Docker образ, может быть запущен как template)
- **OpenSearch**: Индексация и поиск по документам (официальный Docker образ)

### Развертывание

Наше демо развернуто на **Dokploy** ([present.ruka.me](https://present.ruka.me)), где каждый сервис изолирован:

- **Redis:** Отдельный сервис через template (может быть облачным решением)
- **Backend & Worker:** Разделены в Docker Compose для независимого масштабирования
- **Frontend:** Отдельный Dockerfile, деплоится независимо
- **OpenSearch:** Отдельный сервис с persistent volume для данных

Все сервисы взаимодействуют через внутреннюю Docker сеть. Детали оркестрации см. в `docker-compose.yml` и `docker-compose-prod.yml`.

---


## 📁 Структура проекта

```
atomic-hak-3.0/
├── Backend/
│   ├── app/
│   │   ├── api/routes/      # API эндпоинты (проекты, файлы, слайды и т.д.)
│   │   ├── core/            # Основная логика (OpenSearch, Redis, конфиг)
│   │   ├── models/          # Pydantic модели
│   │   ├── services/        # Бизнес-логика
│   │   ├── tasks/           # Фоновые задачи (индексация, экспорт, очистка)
│   │   ├── templates/       # HTML шаблоны слайдов
│   │   └── utils/           # Утилиты
│   ├── main.py              # Точка входа FastAPI приложения
│   ├── worker.py            # Запуск RQ worker
│   ├── requirements.txt     # Python зависимости
├── Frontend/
│   ├── src/
│   │   ├── components/      # React UI компоненты
│   │   ├── pages/           # Страницы
│   │   ├── store/           # Zustand state management
│   │   ├── api/             # API клиент
│   └── package.json         # JavaScript зависимости
├── docker-compose.yml       # Dev оркестрация (все сервисы)
├── docker-compose-prod.yml  # Prod оркестрация (backend/worker)
├── nginx.conf               # Пример конфига Nginx
└── README.md                # Этот файл
```

---


## ⚡ Quick Start

### 1. Clone & Start (Dev)

```bash
git clone <repository-url>
cd atomic-hak-3.0
docker-compose up -d
```

### 2. Access Services

- **Frontend:** [http://localhost:5173](http://localhost:5173)
- **Backend API:** [http://localhost:8000](http://localhost:8000)
- **Swagger Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **OpenSearch:** [http://localhost:9200](http://localhost:9200)
- **Redis:** `localhost:6379`

### 3. Production Deploy

- Use `docker-compose-prod.yml` for backend/worker only
- Frontend can be deployed separately (see Dokploy example)
- Redis/OpenSearch can be cloud-managed (template supported)

---


## 🛠️ Prerequisites

- Docker & Docker Compose (recommended)
- Or for local development:
  - Python 3.11+
  - Node.js 18+
  - Redis
  - OpenSearch

---

## 📚 Documentation & Useful Links

- **Demo:** [https://present.ruka.me/](https://present.ruka.me/)
- **Swagger API:** [https://api-hak-3.ruka.me/docs](https://api-hak-3.ruka.me/docs)
- **Dokploy:** [https://dokploy.com/](https://dokploy.com/) (example deployment platform)
- **OpenSearch:** [https://opensearch.org/](https://opensearch.org/)
- **Redis:** [https://redis.io/](https://redis.io/)
- **FastAPI:** [https://fastapi.tiangolo.com/](https://fastapi.tiangolo.com/)
- **React:** [https://react.dev/](https://react.dev/)

---

## 🖼️ Demo Screenshot

<!-- Вставьте сюда картинку демо, например: docs/demo-placeholder.png -->

---

## 🤝 Contributing

Pull requests and issues are welcome! See the code comments and structure for guidance.

---

## 📄 License

MIT