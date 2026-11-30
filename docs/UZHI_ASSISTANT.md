# UzHi Assistant sozlamasi

UzHi Assistant avval serverdagi FAQ va navigatsiya javoblarini ishlatadi. Ular OpenAI API chaqirmaydi. Tizimga kirgan foydalanuvchining qisqa tashkilot xulosalari ham faqat serverdagi tenant doirasidagi agregatlardan olinadi.

## Render sozlamalari

Quyidagi qiymatlarni Render environment variables orqali kiriting. Ularni Gitga yoki frontendga yozmang.

- `OPENAI_API_KEY` — ixtiyoriy. Mavjud bo‘lsa, FAQga tushmagan qisqa savollar uchun server Responses APIga murojaat qiladi.
- `UZHI_ASSISTANT_MODEL=gpt-6-luna` — ixtiyoriy model tanlovi.

Kalit bo‘lmasa Assistant FAQ, navigatsiya va ruxsatli qisqa xulosalar bilan ishlaydi. Faqat erkin izoh so‘rovlari foydalanuvchiga aniqroq savol berishni so‘raydi.

## Cheklovlar

- So‘rov 1200 belgidan oshmaydi.
- Bir foydalanuvchi/tashkilot uchun daqiqasiga 12 va kuniga 80 ta so‘rov.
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
