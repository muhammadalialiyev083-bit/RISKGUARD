# UzHi Assistant sozlamasi

UzHi Assistant avval serverdagi FAQ va navigatsiya javoblarini ishlatadi. Ular model API chaqirmaydi. Tizimga kirgan foydalanuvchining qisqa tashkilot xulosalari ham faqat serverdagi tenant doirasidagi agregatlardan olinadi.

## Render sozlamalari

Quyidagi qiymatlarni Render environment variables orqali kiriting. Ularni Gitga yoki frontendga yozmang.

- `OPENROUTER_API_KEY` — tavsiya etilgan server-side kalit. Uni frontendga, Gitga yoki chatga yozmang.
- `UZHI_ASSISTANT_MODEL=openrouter/free` — bepul modellar routeri. Pullik model nomiga almashtirmang.
- `UZHI_PUBLIC_URL=https://uzhi-nine.vercel.app` — OpenRouter ilova identifikatori uchun public URL.

`OPENROUTER_API_KEY` bo‘lmasa, mavjud `OPENAI_API_KEY` bilan OpenAI Responses API fallback sifatida ishlaydi. Bir vaqtning o‘zida ikkala kalit mavjud bo‘lsa OpenRouter tanlanadi.
OpenRouter ulanishi uning OpenAI-compatible Chat Completions endpointi orqali bajariladi.

Kalit bo‘lmasa Assistant FAQ, navigatsiya va ruxsatli qisqa xulosalar bilan ishlaydi. Faqat erkin izoh so‘rovlari foydalanuvchiga aniqroq savol berishni so‘raydi.

## Cheklovlar

- So‘rov 1200 belgidan oshmaydi.
- Bir foydalanuvchi/tashkilot uchun daqiqasiga 12 ta umumiy so‘rov.
- Erkin model javoblari kuniga 50 ta; limitdan keyin FAQ, navigatsiya va tenant xulosalari ishlashda davom etadi.
- Modelga SQL, erkin API vositasi yoki boshqa tenant ma’lumoti berilmaydi.
- Assistant BIA tasdiqlash, plan publish, delete yoki audit yozuvini bajarmaydi.

## Tekshiruv

```bash
cd backend
python -m pytest -q
cd ../frontend
npm test
npm run build
```

Deploydan so‘ng `/api/v1/auth/csrf` va tizimga kirgan holda `POST /api/v1/assistant/message` endpointi tekshiriladi. Netlify frontend commitiga, Render esa backend commitiga mos deploy bo‘lishi kerak.
