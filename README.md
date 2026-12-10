# FiscalFlow

Protótipo funcional local para controle mensal de impostos e parcelamentos.

## Como executar

Abra `index.html` em um navegador moderno. Não há servidor ou instalação obrigatória. A biblioteca de leitura de Excel é carregada do CDN do SheetJS; para importar `.xlsx` ou `.xls`, é necessário estar conectado à internet na primeira abertura. CSV funciona diretamente no navegador.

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
- Importação local dos formatos `08.06`, `23.11` e `Pagamentos`, com deduplicação entre arquivos.

## Dados e próximos passos

Os dados ficam somente no `localStorage` do navegador e não são enviados para servidor. Esta é uma base de validação com dados de exemplo; a próxima etapa recomendada é importar as planilhas reais, revisar o mapeamento de colunas e, depois, evoluir para autenticação, banco de dados, anexos e exportação PDF.

Ao usar os arquivos reais, selecione as três planilhas em **Obrigações → Importar planilha**. O aplicativo lê os arquivos localmente, mostra uma prévia e só substitui os dados de exemplo após a confirmação.

## Publicação web

O workflow em `.github/workflows/deploy-pages.yml` publica o conteúdo no GitHub Pages a cada atualização da branch `main`. No primeiro uso, abra as configurações do repositório, entre em **Pages** e selecione **GitHub Actions** como origem. A URL esperada é `https://henriquecvnn-glitch.github.io/Parcelamentos/`.

