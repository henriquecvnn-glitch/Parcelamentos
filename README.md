# FiscalFlow · Parcelamentos

Aplicativo local em Python para controle mensal de impostos e parcelamentos. A interface usa HTML/CSS/JavaScript, enquanto o Flask fornece o servidor e o SQLite mantém os dados no computador.

## Como executar

1. Instale Python 3.11 ou superior.
2. No PowerShell, dentro desta pasta, execute `python -m venv .venv` e `.venv\\Scripts\\Activate.ps1`.
3. Instale as dependências com `pip install -r requirements.txt`.
4. Inicie com `python run.py`.
5. Abra [http://127.0.0.1:5000](http://127.0.0.1:5000).

### Ícone e acesso rápido no Windows

Para iniciar o sistema automaticamente, clique duas vezes em `abrir_fiscalflow.bat`. Com o aplicativo aberto no Chrome, use o menu do navegador e escolha **Instalar FiscalFlow** (ou **Salvar e compartilhar → Instalar página como aplicativo**). O FiscalFlow será adicionado ao Windows com seu ícone próprio.

Se o comando `python` não for reconhecido no Windows, use o Python Launcher (`py run.py`) ou instale o Python marcando a opção **Add Python to PATH**.

O banco será criado automaticamente em `data/parcelamentos.sqlite3`. Ele não é enviado ao GitHub e contém os dados reais somente no computador local.

## O que já está disponível

- Painel gerencial com totais do mês e alertas de vencimento.
- Cadastro de empresas, obrigações e parcelamentos.
- Registro de pagamentos e atualização da situação.
- Filtros por mês, empresa e situação.
- Importação com leitura da primeira aba, prévia dos registros e confirmação.
- Exportação de relatórios em CSV.
- Backup e restauração em JSON.
- Aplicativo web instalável (PWA) e suporte básico offline.
- Deploy automatizado no GitHub Pages via GitHub Actions.
- Importação dos formatos `08.06`, `23.11` e `Pagamentos`, com deduplicação entre arquivos e persistência no SQLite local.

## Dados e próximos passos

Os dados ficam no SQLite do servidor local. O `localStorage` é usado apenas como cópia de continuidade caso a interface seja aberta sem o servidor. A API Python já oferece leitura e gravação do estado, health check e importação de arquivos Excel.

Ao usar os arquivos reais, selecione as planilhas em **Obrigações → Importar planilha**. O aplicativo mostra uma prévia e só substitui os dados atuais após a confirmação.

## Publicação web

O workflow em `.github/workflows/deploy-pages.yml` publica o conteúdo no GitHub Pages a cada atualização da branch `main`. No primeiro uso, abra as configurações do repositório, entre em **Pages** e selecione **GitHub Actions** como origem. A URL esperada é `https://henriquecvnn-glitch.github.io/Parcelamentos/`.
