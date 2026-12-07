# Dra. Mariane Chicarelli — Sistema de gestão odontológica

Versão 1.0.0 · Dezembro de 2026 · Veltrix

Sistema completo adaptado da base da clínica da Dra. Eduarda, com identidade própria em verde-petróleo e dourado, logo exclusiva, navegação renovada e melhorias nos fluxos de agenda e financeiro.

## Instalação rápida no Coolify

1. Extraia o ZIP e abra a pasta `Mariane_Chicarelli_Clinica`.
2. Envie **os arquivos de dentro dessa pasta** para a raiz de um novo repositório no GitHub. O `Dockerfile`, `requirements.txt`, `wsgi.py` e a pasta `app` devem ficar na raiz.
3. No Coolify, crie uma aplicação a partir desse repositório e escolha o **Build Pack / Build strategy: Dockerfile**. Base Directory: `/`. Dockerfile Location: `/Dockerfile`.
4. Configure **Ports Exposes: `8000`** e o domínio da aplicação.
5. **Antes do primeiro uso, adicione um Volume Mount em Persistent Storage com Destination Path `/data`.** Use um volume exclusivo, por exemplo `mariane-clinica-data`. Banco, fotos e chave da sessão ficam nesse caminho. Ao atualizar, reutilize o mesmo volume.
6. As variáveis `DB_PATH=/data/mariane_chicarelli.sqlite3`, `UPLOAD_FOLDER=/data/uploads`, `PORT=8000` e `TZ=America/Sao_Paulo` já estão no Dockerfile. Com domínio HTTPS, defina `COOKIE_SECURE=1` nas variáveis do Coolify.
7. Clique em Deploy. A verificação de saúde usa `/health` e deve retornar `{"status":"ok","version":"1.0.0"}`.
8. Abra o domínio e **crie o usuário principal, a senha de entrada e a senha separada do financeiro**. Não existe senha padrão.
9. Em Configurações, preencha telefone, endereço, e-mail, CNPJ e responsável/CRO. Esses dados aparecem nos documentos e mensagens.

Esta instalação começa com a Dra. Mariane cadastrada como profissional, sem pacientes, cobranças, fotos, usuários ou dados da outra clínica.

## O que está incluído

| Área | Recursos |
| --- | --- |
| Visão geral | Consultas de hoje, pacientes, orçamentos, pendências, próximos sete dias e resumo financeiro protegido |
| Agenda | Dia, semana, mês e lista; filtro por profissional; cadastro rápido de paciente; remarcação; confirmação pelo WhatsApp |
| Pacientes | Busca que reconhece acentos, cadastro completo, paginação, painel individual e histórico |
| Orçamentos e tratamento | Múltiplos orçamentos, aprovação para o plano, etapas de procedimentos e registro de conclusão |
| Prontuário | Anamnese, alergias, evolução clínica, materiais, intercorrências, conduta e retorno |
| Odontograma | 32 dentes permanentes FDI, condições por dente, observações e salvamento individual |
| Documentos e fotos | Modelos editáveis, impressão, assinatura desenhada na tela, fotos do tratamento e linha do tempo |
| Financeiro | Receitas, despesas, descontos, parcelamento, pagamentos parciais, contas a receber/pagar e exportações PDF/Excel/CSV |
| Caixa e profissionais | Abertura/fechamento, histórico de caixa, cadastro de profissionais e repasses |
| Retornos e contatos | Tarefas, prioridades, próximos contatos e acompanhamento de interessados |
| Aniversários | Lista e mensagem pronta para enviar no WhatsApp |
| Administração | Usuários, perfis, troca de senha, preferências, registro de ações e backup com banco e fotos |

## Fluxo de cobrança e recebimento

- **Criar ou aprovar um orçamento não registra receita nem pagamento.** A aprovação inclui o procedimento no plano.
- **Cobrar tudo** cria valores a receber para os procedimentos que ainda não possuem cobrança. O recebimento é registrado depois.
- O formulário de cobrança permite selecionar explicitamente uma situação já paga. Se escolher parcelamento com a primeira parcela paga, as demais ficam pendentes.
- O sistema considera cobranças pendentes e pagas ao calcular quanto ainda pode ser cobrado pela ficha. Repetir o atalho não duplica a dívida do mesmo procedimento.
- Ao receber um valor pelo plano, as cobranças existentes são abatidas antes de criar um novo lançamento.
- Pagamentos parciais atualizam o saldo. Valores acima do saldo são recusados e lançamentos quitados não recebem outra baixa.
- O resumo financeiro do painel soma o histórico de pagamentos na data do recebimento, inclusive pagamentos parciais.

## Perfis e acesso

| Perfil | Acesso |
| --- | --- |
| Administrador | Rotina clínica, financeiro, dados da clínica, equipe, integrações e backup |
| Financeiro | Rotina clínica e gestão financeira; troca da própria senha |
| Recepção / Profissional | Rotina clínica e ficha do paciente, inclusive consulta ao resumo individual; sem alterar cobranças e sem acesso ao financeiro geral; troca da própria senha |

O financeiro geral exige uma senha adicional e volta a bloquear após 30 minutos sem atividade financeira. Usuários sem perfil administrativo não recebem chaves de integração, hashes de senha ou a lista de usuários nas páginas de configuração.

## Agenda

Sobreposições são bloqueadas para o mesmo profissional e para o mesmo paciente, inclusive pela ficha, por arrastar no calendário ou em solicitações simultâneas. Profissionais diferentes podem atender pacientes diferentes ao mesmo tempo. Consultas canceladas liberam o horário. Se não informar o término, o sistema usa 30 minutos. O consultório trabalha no horário de Brasília.

Ao abrir uma consulta na agenda, o botão **Confirmar** abre o WhatsApp com uma mensagem preenchida. O envio é feito pela pessoa que está operando o WhatsApp.

## WhatsApp, Asaas e documentos

As mensagens de consulta, cobrança e aniversário abrem o WhatsApp para revisão e envio. **Esta versão não inclui disparo automático por API de WhatsApp.**

A função de gerar cobrança Asaas herdada da base fica disponível após configurar a chave e o ambiente da conta em Configurações. A conta é externa; não é necessário configurá-la para usar o controle financeiro manual. Não foi emitida cobrança real nem realizada validação com uma conta Asaas nesta entrega. As baixas neste pacote são manuais; não há webhook de confirmação automática.

Impressões clínicas podem ser salvas em PDF usando a impressão do navegador. O relatório financeiro também tem exportação PDF própria. As assinaturas dos formulários são desenhos capturados na tela; o pacote não integra certificado digital.

## Backup e atualização

**Backup manual:** Configurações → Baixar backup. O ZIP inclui uma cópia consistente do SQLite e as fotos. Preserve cópias fora do servidor também.

**Backup semanal no Coolify:** adicione uma Scheduled Task com o comando:

```sh
python /app/scripts/backup.py --destination /data/backups --keep 8
```

Use a frequência `0 3 * * 0`, domingo às 03:00 **no fuso configurado no servidor de implantação do Coolify**. Execute uma vez por “Execute now” e confira a mensagem “Backup criado”. O script guarda os oito backups mais recentes; o agendamento precisa ser cadastrado no Coolify.

**Atualizar:** baixe um backup, envie o código atualizado ao mesmo repositório e faça redeploy mantendo o volume `/data` e os mesmos caminhos do banco e de uploads. Não use `docker compose down -v`, pois essa opção remove volumes.

**Restaurar:** pare o aplicativo; preserve uma cópia dos dados atuais; extraia `database.sqlite3` do backup para o caminho configurado em `DB_PATH`; restaure a pasta `uploads` em `UPLOAD_FOLDER`; remova arquivos antigos `-wal` e `-shm` somente com o app parado e após preservar a cópia atual; reinicie. Restaure o banco e as fotos do mesmo backup.

## Uso local

No Windows, instale Python 3.12 ou superior e execute `Iniciar_Windows.bat`. O primeiro uso instala dependências e exige conexão. Os dados locais ficam em `instance/`; abra `http://127.0.0.1:5000`.

Em outros ambientes:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python run.py
```

Com Docker Compose:

```sh
docker compose up -d --build
```

Abra `http://localhost:8000`. O modo Compose já cria um volume persistente próprio.

## Código, identidade e validação

A pasta `identidade-visual/` contém a logo PNG transparente e um monograma SVG para uso no aplicativo. A identidade já está aplicada ao login, menu e impressões. As bibliotecas de interface estão incluídas no pacote, sem depender de CDN para abrir agenda ou formulários.

A suíte de integração está em `tests/test_workflows.py`:

```sh
python -m unittest discover -s tests -v
```

Veja `VALIDACAO.md` para o escopo de verificação. O arquivo `.env.example` lista as variáveis de implantação. A chave de sessão pode ser fornecida por `SECRET_KEY`; se ficar vazia, uma chave aleatória é criada e preservada no volume de dados.

SQLite atende uma instalação em um servidor com volume local. Use uma única instância gravando nesse volume; o Gunicorn está configurado com um processo e quatro threads. O sistema consulta o servidor para salvar e ler prontuários. A instalação como aplicativo não dá acesso offline aos dados dos pacientes.

Referências de implantação: [Dockerfile no Coolify](https://coolify.io/docs/applications/builds/dockerfile), [Persistent Storage](https://coolify.io/docs/applications/configuration/persistent-storage) e [Scheduled Tasks](https://coolify.io/docs/applications/operations/scheduled-tasks).
