# Roteiro de apresentação: recuperação e alteração de senha

Este roteiro pode ser usado como base para os slides e para a explicação oral.
Os trechos de código foram resumidos para caber na apresentação; a implementação
completa está nos arquivos do projeto.

## Slide 1 — Objetivo da funcionalidade

### No slide

- Permitir que uma pessoa que esqueceu a senha recupere o acesso à conta.
- Enviar um link temporário para o e-mail cadastrado.
- Permitir a criação de uma nova senha após validar o link.
- Evitar revelar se um endereço de e-mail está ou não cadastrado.

### Explicação para apresentar

O fluxo começa na tela de login, onde existe o link “Esqueci minha senha”.
A pessoa informa o endereço de e-mail associado à conta. O sistema procura uma
conta ativa e, quando encontra, envia uma mensagem com um link individual e
temporário. Ao abrir o link, a pessoa informa e confirma a nova senha. O Django
valida o token e salva a senha de forma protegida.

## Slide 2 — Componentes envolvidos

### No slide

| Componente | Responsabilidade |
|---|---|
| `loja/forms/AuthForm.py` | Validar e-mail e dados da nova senha |
| `loja/views/AuthView.py` | Receber as requisições e coordenar o fluxo |
| `loja/urls/AuthUrls.py` | Associar endereços às views |
| `loja/services.py` | Criar o link e enviar o e-mail |
| `loja/templates/auth/` | Exibir formulários e mensagens |
| `loja/templates/email/` | Conteúdo HTML e texto do e-mail |
| `projeto3/settings.py` | Configurações de e-mail e validade do token |

### Explicação para apresentar

O fluxo está separado em camadas. Formulários cuidam da validação de dados,
views tratam as requisições HTTP, URLs conectam os endereços às views, e o
serviço de e-mail concentra a preparação e o envio da mensagem. Os templates
separam a apresentação visual da lógica Python.

## Slide 3 — Formulário e endereço de recuperação

### No slide

O formulário `RecoveryForm` utiliza o campo de e-mail do Django:

```python
class RecoveryForm(forms.Form):
    email = forms.EmailField(
        label='E-mail',
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'autocomplete': 'email',
        }),
    )
```

- `required=True`: não aceita campo vazio.
- `EmailField`: valida o formato do endereço.
- A URL `/recovery` chama `recovery_view`.
- O link de recuperação aparece na tela de login.

### Explicação para apresentar

O navegador envia o endereço preenchido, mas a validação não depende apenas do
navegador: o formulário do Django valida os dados no servidor. Isso impede que
um valor vazio ou malformado siga para a consulta ao banco. A rota é nomeada
`recovery`, permitindo que templates e código usem o nome da URL em vez de
escrever caminhos fixos em vários lugares.

## Slide 4 — O que acontece ao solicitar a recuperação

### No slide

Resumo da lógica de `recovery_view`:

```text
POST /recovery
    ├── valida o formulário
    ├── aplica limite de solicitações por IP
    ├── procura usuário ativo pelo e-mail
    ├── se encontrado, solicita o envio do e-mail
    └── mostra uma resposta genérica
```

- A busca ignora diferenças entre maiúsculas e minúsculas (`email__iexact`).
- O limite atual é de cinco solicitações por IP a cada 15 minutos.
- E-mails existentes e inexistentes recebem a mesma confirmação.

### Explicação para apresentar

Depois que o formulário é validado, a view procura um usuário ativo pelo
endereço informado. O limite de solicitações reduz tentativas abusivas. A
mensagem exibida é propositalmente igual nos dois casos: assim, uma pessoa
externa não consegue usar a página para descobrir quais e-mails estão
cadastrados. Quando ocorre uma falha de SMTP ou de rede, a view registra o
erro no log do servidor sem revelar detalhes técnicos na resposta ao usuário.

## Slide 5 — Token e montagem do link

### No slide

O serviço `send_recovery_email` prepara os dados do link:

```python
uid = urlsafe_base64_encode(force_bytes(user.pk))
token = default_token_generator.make_token(user)
```

- O identificador do usuário é codificado para ser incluído na URL.
- O token é gerado pelo mecanismo nativo de autenticação do Django.
- A URL aponta para `change_password/<uidb64>/<token>/`.
- O token tem validade limitada e está vinculado ao estado da conta.

### Explicação para apresentar

O link não usa um hash fixo nem um token salvo manualmente no perfil. O Django
gera um token próprio, que é validado junto com o identificador do usuário. O
token expira conforme `PASSWORD_RESET_TIMEOUT`, configurado por padrão para
uma hora. Depois que a senha é alterada, o token anterior deixa de ser válido,
o que impede a reutilização do mesmo link.

## Slide 6 — Preparação e envio do e-mail

### No slide

O serviço `loja/services.py`:

1. Monta a URL de redefinição.
2. Renderiza as versões texto e HTML.
3. Cria uma mensagem com `EmailMultiAlternatives`.
4. Envia usando `DEFAULT_FROM_EMAIL`.

Templates usados:

- `loja/templates/email/recovery.txt`
- `loja/templates/email/recovery.html`

### Explicação para apresentar

O destinatário recebe a versão HTML, que contém um botão para criar uma nova
senha, e também uma versão em texto simples, útil em clientes de e-mail que não
exibem HTML. Se `PASSWORD_RESET_BASE_URL` estiver configurada, o serviço usa
essa URL pública. Caso contrário, constrói o endereço a partir da requisição.
Por isso, em produção é importante configurar uma URL que o destinatário
consiga acessar; `localhost` só aponta para o próprio dispositivo.

## Slide 7 — Configuração SMTP

### No slide

As configurações são lidas de variáveis no `.env`:

```dotenv
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=true
EMAIL_USE_SSL=false
EMAIL_HOST_USER=seu-endereco@gmail.com
EMAIL_HOST_PASSWORD=sua-senha-de-app
DEFAULT_FROM_EMAIL=seu-endereco@gmail.com
```

- O `.env` fica na raiz do projeto Django e não deve ser enviado ao Git.
- Para Gmail, usar uma senha de app, não a senha normal da conta.
- Sem `EMAIL_HOST`, o backend de desenvolvimento imprime o e-mail no terminal.

### Explicação para apresentar

O projeto carrega o `.env` com `python-dotenv`. As credenciais ficam fora do
código-fonte, reduzindo o risco de serem publicadas no repositório. Em
desenvolvimento, se não houver configuração SMTP, o Django usa o backend de
console: ele mostra a mensagem no terminal, mas não a entrega. Com host e
credenciais válidos, a aplicação usa o backend SMTP. Neste projeto, o envio
SMTP foi testado e o e-mail de recuperação chegou ao destinatário.

## Slide 8 — Validação e alteração da senha

### No slide

Na view `change_password`:

```text
1. Decodifica o identificador do usuário.
2. Confirma que a conta existe e está ativa.
3. Verifica o token e sua validade.
4. Valida a nova senha e sua confirmação.
5. Salva a senha com user.set_password().
6. Redireciona para o login.
```

- Token inválido ou expirado: mensagem de erro e resposta HTTP 400.
- Senhas diferentes: o formulário rejeita a submissão.
- `set_password()` armazena a senha usando o hash seguro do Django.

### Explicação para apresentar

Ao abrir o link, a view verifica o usuário e o token antes de exibir o
formulário. Isso impede a alteração por meio de um link inválido ou expirado.
No envio, `ChangePasswordForm` exige a nova senha e sua confirmação. Se os
valores forem iguais e válidos, `set_password()` aplica o mecanismo de hash do
Django; a senha não é armazenada em texto puro. Em seguida, a pessoa pode entrar
com a senha nova.

## Slide 9 — Alteração para uma pessoa já autenticada

### No slide

- A rota `/change-password/` é diferente da recuperação por e-mail.
- Exige uma sessão autenticada.
- Solicita a senha atual e a nova senha.
- Usa `AuthenticatedPasswordChangeForm`, baseado no formulário do Django.
- `update_session_auth_hash()` mantém a sessão ativa após a troca.

### Explicação para apresentar

O projeto também permite trocar a senha nas configurações da conta, quando a
pessoa já está autenticada. Essa operação confirma a senha atual e não precisa
de token enviado por e-mail. A view atualiza o hash da sessão para que a pessoa
não seja desconectada imediatamente após alterar a senha. Portanto, essa rota
não deve ser confundida com o fluxo de recuperação para quem perdeu acesso.

## Slide 10 — Segurança e testes

### No slide

- Resposta genérica protege a privacidade das contas.
- Limite por IP reduz solicitações repetidas.
- Token nativo expira e não pode ser reutilizado após a troca.
- A senha é salva pelo mecanismo seguro do Django.
- A suíte tem testes de envio, tokens e alteração de senha.

### Explicação para apresentar

Os testes cobrem o envio em backend de teste, a resposta para endereços
existentes e inexistentes, o limite de solicitações, tokens inválidos ou
expirados, reutilização do link, alteração efetiva da senha e login com a nova
senha. Para executar todos os testes, use `python manage.py test` a partir do
diretório `projeto3-main`.

Há um ponto de configuração importante: `AUTH_PASSWORD_VALIDATORS` está vazio
atualmente. O formulário chama os validadores de senha do Django, mas, sem
validadores configurados, não há regras adicionais de complexidade. A
confirmação de que os dois campos são iguais continua sendo verificada.

Para implantação com vários servidores, configure um cache compartilhado para
que o limite por IP seja comum entre as instâncias. Também configure
`PASSWORD_RESET_BASE_URL` com o endereço público da aplicação.

## Encerramento sugerido

“Com essa funcionalidade, a pessoa pode recuperar o acesso sem intervenção
manual. O Django valida o link temporário, o sistema protege a privacidade ao
responder à solicitação, e a nova senha é armazenada usando os mecanismos de
segurança da própria plataforma.”
