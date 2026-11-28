# Frontend Seu Caetano do Sul

Frontend JavaScript/Vite conectado ao backend FastAPI. O chat lista serviços de demonstração, busca agendamentos sintéticos; as abas de risco e gestão carregam registros do Supabase por meio do backend. Confirmações, cancelamentos e remarcações continuam sendo simulações e não alteram dados.

## Iniciar

```powershell
cd "C:\Users\NVME 512GB\Documents\Codex\2026-11-24\pr\outputs\seu-caetano-frontend"
npm run dev
```

Mantenha o backend ativo em `http://127.0.0.1:8000`. Se a URL for outra, configure `VITE_API_BASE_URL` no `.env` do frontend e reinicie o Vite. Nunca coloque chaves do Supabase ou tokens nesse arquivo.

Os registros mostrados são fictícios e a priorização de risco é apenas ilustrativa.
