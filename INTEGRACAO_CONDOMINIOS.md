# FiscalFlow — versão integrada de desenvolvimento (Condomínios)

## O que foi melhorado nesta versão

- Painel condominial com indicadores separados para **a conciliar**, **a pagar confirmado**, **quitados**, **alertas** e **fora do controle**.
- Despesas condominiais não são classificadas como tributos.
- Valores sem boletos/documentos conferidos não são tratados como dívidas comprovadas da construtora.
- Responsabilidade da construtora/proprietário conforme regra existente no motor original e planilha de entrega das chaves; campos continuam sujeitos à qualidade da fonte.
- Filtro por responsabilidade, status, unidade e competência; interface de registro de decisão com evidência.
- Importação de planilhas com confirmação explícita e backup prévio para substituição.
- Backup ZIP local com controle.xlsx, entregas.xlsx, PDFs recebidos, relatórios e cópia consistente do Histórico.sqlite.
- Download dos backups gerados e lista de cópias locais; retenção de até 12 backups por empreendimento.
- Confirmação de salvamento assíncrono no FiscalFlow fiscal, sem mostrar valores fictícios como se fossem registros carregados.
- Testes automatizados usam apenas bytes e registros sintéticos.

## Instalação no Windows

1. Faça cópia de segurança das pastas existentes e de todos os bancos originais antes de testar.
2. Entre na pasta do projeto e execute `git pull --ff-only origin feature/condominios-integracao`.
3. Encerre o servidor antigo que esteja escutando `127.0.0.1:5055`.
4. Execute `instalar_fiscalflow_dev.bat` e abra `http://127.0.0.1:5000`.
5. Selecione Condomínios > empreendimento, carregue primeiro a planilha de controle e depois a planilha de entrega das chaves (se houver).
6. Depois de importar PDFs, concilie e revise alertas. Registre decisões somente com justificativas identificáveis.
7. Clique em **Criar backup completo**; um ZIP será gerado na pasta do empreendimento e poderá ser baixado.

## Caminhos (desenvolvimento)

`%LOCALAPPDATA%\FiscalFlow\development\condominios\livus-oriente\`

`%LOCALAPPDATA%\FiscalFlow\development\condominios\livus-barena\`

`%LOCALAPPDATA%\FiscalFlow\development\parcelamentos.sqlite3`

Esses caminhos são separados de produção e ficam fora do repositório. A atualização do GitHub não migra os dados antigos.

## Limitações que continuam exigindo validação

- O leitor legado de PDFs do **Livus Barena** ainda não suporta comprovadamente o formato do empreendimento; importação/conciliacão de PDFs Barena segue bloqueada. O painel por planilha funciona.
- O motor original de Livus Oriente possui validações específicas do layout dos boletos CondoConta e das colunas da planilha; utilizar documentos reais requer conferência com amostra autorizada.
- Outlook/WhatsApp permanecem no aplicativo original, sem automação embutida no menu integrado. A versão 3.4 citada em conversas anteriores não foi localizada como pacote independente no repositório.
- O aplicativo é **local**, não possui autenticação de usuários nem proteção completa de produção, e não deve ter a porta exposta à rede ou internet.
- Backups ZIP locais não substituem cópia externa segura nem teste de restauração. Não foi implementada restauração automática de arquivos corporativos.
- Não foi feita migração de nenhum banco, planilha ou boleto real das conversas para GitHub.
- O fluxo GitHub Actions executa testes unitários e sintaxe em Linux; **a operação real Windows, Outlook e PDF ainda precisa de teste de aceite**.

## Referências funcionais preservadas

Conciliação por unidade/competência, identificação de duplicidades pelo SHA-256, comparação com valor do controle, entrega das chaves (proprietário a partir do mês seguinte), decisões auditadas, exportação Excel, histórico e recebimentos. A categorização “PAGO” na origem exige confirmação por competência.

**Não mesclar esta branch na main antes de completar os testes operacionais com dados de teste e validar a política corporativa de backup e confidencialidade.**

## Acesso simplificado
O instalador e o atalho de desenvolvimento abrem `http://127.0.0.1:5055/`. A porta 5000 fica reservada para uma execução de produção separada, evitando confusão com um servidor antigo. As informações locais já existentes no banco de desenvolvimento são preservadas.
