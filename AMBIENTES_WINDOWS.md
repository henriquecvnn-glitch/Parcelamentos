# FiscalFlow — ambientes Windows

O projeto continua sendo Flask + SQLite + HTML/CSS/JavaScript. **O GitHub recebe somente código**.

## Instalação no computador pessoal

1. Instale Python 3.11 ou superior (incluindo o launcher `py`) e Git.
2. Clone o repositório: `git clone https://github.com/henriquecvnn-glitch/Parcelamentos.git`.
3. Entre na pasta `Parcelamentos`.
4. Execute `instalar_fiscalflow_dev.bat` com duplo clique. O script prepara o `.venv`, instala as dependências e abre o navegador.
5. Em usos seguintes, execute `abrir_fiscalflow.bat` (ou `instalar_fiscalflow_dev.bat` se houver novas dependências).

O ambiente de desenvolvimento utiliza `%LOCALAPPDATA%\FiscalFlow\development\parcelamentos.sqlite3` e só deve usar dados fictícios.

## Produção

Para executar a produção, configure `FISCALFLOW_ENV=production` e `FISCALFLOW_DATA_DIR` para uma pasta persistente **fora do repositório**; por padrão fica em `%USERPROFILE%\FiscalFlow\dados\production\parcelamentos.sqlite3`. Se usar o atalho `iniciar_fiscalflow_producao.bat`, o caminho será `%LOCALAPPDATA%\FiscalFlow\production\parcelamentos.sqlite3`.

**Atenção:** dados históricos de instalações anteriores em `data/parcelamentos.sqlite3` **não são migrados automaticamente**. Faça backup da instalação antiga e migre explicitamente para o local de produção antes de usar dados reais na nova versão. Não copie dados reais para um computador pessoal sem autorização.

O arquivo SQLite é mantido fora do checkout, de modo que `git pull` e a atualização de dependências não o sobrescrevam. Para segurança contra falhas de disco, mantenha backups externos conforme a política da empresa. **Isto não é ainda uma migração com controle de versão de esquema**.

## Segurança

- Não execute Flask com `debug=True`.
- Não exponha a porta 5000 à rede externa; o app só atende `127.0.0.1`.
- Não faça commit de bancos, planilhas, arquivos CSV, backups ou dados corporativos.
- O GitHub Pages publica somente uma interface estática, não o servidor SQLite. Não use o site estático para dados reais.
- Revisar o fluxo de cache/localStorage antes de operar em produção: dados podem permanecer no navegador; use perfis distintos para desenvolvimento e produção.

## Testes mínimos

`python -m unittest discover -s tests -v`

Para verificar o SQLite manualmente: `python -c "from config import DB_PATH; print(DB_PATH)"`, depois `python run.py`.

## Atualizações

Trabalhe em branch separada, rode os testes e valide a interface antes de integrar à `main`. Nunca substitua a pasta de dados com arquivos do Git.
