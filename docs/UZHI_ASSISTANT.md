# UzHi Assistant sozlamasi

UzHi Assistant avval serverdagi FAQ va navigatsiya javoblarini ishlatadi. Ular model API chaqirmaydi. Tizimga kirgan foydalanuvchining qisqa tashkilot xulosalari ham faqat serverdagi tenant doirasidagi agregatlardan olinadi.

## Render sozlamalari

Quyidagi qiymatlarni Render environment variables orqali kiriting. Ularni Gitga yoki frontendga yozmang.

- `OPENROUTER_API_KEY` — tavsiya etilgan server-side kalit. Uni frontendga, Gitga yoki chatga yozmang.
- `UZHI_ASSISTANT_MODEL=openrouter/free` — bepul modellar routeri. Pullik model nomiga almashtirmang.
- `UZHI_PUBLIC_URL=https://uzhi-nine.vercel.app` — OpenRouter ilova identifikatori uchun public URL.
- `CSRF_TRUSTED_ORIGINS` va `CORS_ALLOWED_ORIGINS` qiymatlarida `https://uzhi-nine.vercel.app` bo‘lsin. Render’da ular alohida belgilangan bo‘lsa, koddagi standart qiymatlar ularni almashtirmaydi.

`OPENROUTER_API_KEY` bo‘lmasa, mavjud `OPENAI_API_KEY` bilan OpenAI Responses API fallback sifatida ishlaydi. Bir vaqtning o‘zida ikkala kalit mavjud bo‘lsa OpenRouter tanlanadi.
OpenRouter ulanishi uning OpenAI-compatible Chat Completions endpointi orqali bajariladi.

Kalit bo‘lmasa Assistant FAQ, navigatsiya va ruxsatli qisqa xulosalar bilan ishlaydi. Faqat erkin izoh so‘rovlari foydalanuvchiga aniqroq savol berishni so‘raydi.

## Cheklovlar

- So‘rov 1200 belgidan oshmaydi.
- Bir foydalanuvchi/tashkilot uchun daqiqasiga 12 ta umumiy so‘rov.
- Erkin model javoblari kuniga 50 ta; limitdan keyin FAQ, navigatsiya va tenant xulosalari ishlashda davom etadi.
- Modelga SQL, erkin API vositasi yoki boshqa tenant ma’lumoti berilmaydi.
- Assistant BIA tasdiqlash, plan publish, delete yoki audit yozuvini bajarmaydi.
- Suhbatlar serverdagi Postgresda foydalanuvchi va tashkilotga bog‘lanadi. Har biri alohida ochiladi; o‘chirish tasdiqlanganda xabarlari bilan birga o‘chadi. Suhbat matni modelga faqat zarur bo‘lganda oxirgi to‘rtta xabar bilan yuboriladi.

## Tekshiruv

```bash
cd backend
python -m pytest -q
cd ../frontend
npm test
npm run build
npm run test:assistant # local Vite :5209 va Chromium mavjud bo‘lganda
```

Deploydan so‘ng Vercel’dagi `/api/v1/auth/csrf`, tizimga kirgan holda `POST /api/v1/assistant/message`, `GET /api/v1/assistant/conversations`, `GET`/`DELETE /api/v1/assistant/conversations/<uuid>` endpointlari tekshiriladi. `DELETE` uchun CSRF va suhbat egasi tekshiruvi majburiy. Vercel frontend commitiga, Render esa backend commitiga mos deploy bo‘lishi kerak. `backend/release.py` yangi `assistant.0001_initial` migratsiyasini qat’iy release nazoratiga qo‘shadi; production’da faqat mavjud baza backupi, `release.py --check` va tekshirilgan deployment tartibi bilan ishga tushiring.
