# FiscalFlow + Gestão Condominial — integração inicial

## Origem dos códigos
- FiscalFlow: `henriquecvnn-glitch/Parcelamentos`.
- Motor condominial: `henriquecvnn-glitch/gestao-condominial`. **A versão disponibilizada neste repositório é o estado auditado 3.5 beta; não foi localizada implementação separada comprovada da 3.4.**
- Código do motor instalado em `%LOCALAPPDATA%\FiscalFlow\components\gestao-condominial`, fora do Git. O aplicativo utiliza esse motor por importação supervisionada, sem duplicar códigos na aplicação principal.

## Instalação Windows
1. Atualize a branch de integração após revisão.
2. Execute `instalar_fiscalflow_dev.bat`; instala Flask, openpyxl, PyMuPDF e clona a versão pública do motor condominial.
3. Abra `http://127.0.0.1:5000` e clique **Condomínios**.
4. Selecione Livus Oriente ou Livus Barena, importe planilha `Taxa condominial`, entrega de chaves (quando disponível) e os PDFs manualmente.
5. Para Oriente, clique **Conciliar PDFs recebidos**, confira exceções e registre decisões com justificativa.
6. Gere um backup e exporte o relatório Excel.

## O que está integrado
- Menu único, painel de competências por empresa, status/responsável, alertas e valores.
- Cadastro de controle e anexos locais, PDFs validados por assinatura e deduplicados por SHA-256.
- Reuso do legado para conciliação Oriente, decisões auditadas, backup e exportação.
- Bancos condominiais independentes por empresa e ambiente. Não há mistura com obrigações tributárias nem migração automática de banco.

## Limitações verificadas e segurança
- **Barena:** o motor legado ainda exige o texto 'livus oriente' dentro de PDF. A conciliação de PDFs Barena foi bloqueada até adaptar/testar o leitor. Painel baseado em planilha é permitido.
- **Outlook e WhatsApp:** não habilitados dentro do FiscalFlow nesta etapa. O motor antigo mantém os recursos originais. A automação Outlook requer Windows/pywin32 e testes em Outlook Desktop; WhatsApp requer Playwright/Chromium e sessão autorizada.
- **Backups:** o backup do motor antigo inclui Histórico.sqlite e PDFs de Resultados/Boletos, mas pode não incluir a planilha de controle nem todas as pastas de PDFs. Guarde cópias adicionais das planilhas e diretórios completos.
- Não há sincronização de dados corporativos via GitHub nem importação das planilhas reais disponíveis em conversas anteriores. Dados reais devem ser migrados localmente, após backup e autorização.
- Servidor local usa loopback. O aplicativo não possui autenticação nem proteção contra CSRF; não exponha a porta ou utilize dados reais em máquina compartilhada.
- **Aguardar validação em Windows** antes de alterar a main ou a rotina de produção.
