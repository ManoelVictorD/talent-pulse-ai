from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import pandas as pd
import time
import random
import os
from datetime import datetime # <<< NOVA ADIÇÃO: Para a data de coleta

# Importar classes para esperar elementos (WebDriverWait e expected_conditions)
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


# URL do Infojobs para vagas de "Desenvolvedor Software"
url_base = "https://www.infojobs.com.br/vagas-de-desenvolvedor-software.aspx"

# Criar a pasta 'data' se não existir
if not os.path.exists('data'):
    os.makedirs('data')

print(f"Iniciando coleta de dados de: {url_base} usando Selenium...")

# --- Configuração do WebDriver (Gerenciamento Automático) ---
service = ChromeService(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service)
# --- Fim da Configuração do WebDriver ---

try:
    driver.get(url_base)
    print("Página carregada com sucesso! Aguardando o carregamento dos elementos...")
    time.sleep(7) # Tempo inicial para a página de resultados carregar

    # --- NOVO TRECHO: Lidar com o Popup de Confirmação ---
    print("Verificando a existência do popup de confirmação...")
    try:
        # Espera até que o botão "Confirmar" seja clicável (tempo máximo de 10 segundos)
        # O By.XPATH é útil quando queremos buscar por texto visível
        confirmar_button = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Confirmar')]"))
        )
        confirmar_button.click()
        print("Popup de confirmação clicado com sucesso!")
        time.sleep(2) # Pequena pausa para o popup fechar
    except Exception as e:
        print(f"AVISO: Popup de confirmação não encontrado ou não foi clicável. Prosseguindo... ({e})")
        # Se o popup não aparecer ou já tiver sido clicado, o script continua sem erro
    # --- FIM DO NOVO TRECHO ---

    # Lista para armazenar os dados das vagas
    dados_vagas = []

    # Usar BeautifulSoup para analisar o HTML da página de resultados
    soup_resultados = BeautifulSoup(driver.page_source, 'html.parser')

    # ENCONTRAR TODOS OS "CARDS" DE VAGAS NA PÁGINA DE RESULTADOS
    job_cards = soup_resultados.find_all('div', class_='js_rowCard')

    print(f"Encontrados {len(job_cards)} cards de vagas na página de resultados.")

    if not job_cards:
        print("Nenhum card de vaga encontrado com a classe 'js_rowCard'. Verifique a estrutura HTML da página de resultados.")
        print("Pode ser que a classe do container principal mudou ou seja outra.")

    for i, card in enumerate(job_cards):
        titulo = "N/A"
        link_vaga = "N/A"
        empresa = "N/A"
        localizacao = "N/A"
        resumo = "N/A" # Agora será preenchido
        
        # --- NOVO TRECHO PARA EXTRAIR TÍTULO E LINK CORRETAMENTE ---
        # Encontra a tag <a> que contém o h2 e é o link principal do card
        link_tag = card.find('a', class_='text-decoration-none')
        if link_tag:
            # Extrai o link (href) da tag <a>
            if link_tag.get('href') and link_tag.get('href').startswith('/'):
                link_vaga = "https://www.infojobs.com.br" + link_tag.get('href')
            else:
                link_vaga = link_tag.get('href')

            # Encontra a tag <h2> DENTRO dessa tag <a> para extrair o título
            titulo_h2 = link_tag.find('h2', class_='h3 font-weight-bold text-body mb-8')
            if titulo_h2:
                titulo = titulo_h2.text.strip()
        # --- FIM DO NOVO TRECHO ---

        # Extrair Nome da Empresa da página de resultados
        empresa_div_text_body = card.find('div', class_='text-body')
        if empresa_div_text_body:
            empresa_strong = empresa_div_text_body.find('strong')
            empresa_a = empresa_div_text_body.find('a')
            
            if empresa_strong:
                empresa = empresa_strong.text.strip()
            elif empresa_a:
                empresa = empresa_a.text.strip() 

        # Extrair Localização da página de resultados
        localizacao_div = card.find('div', class_='small text-medium mr-24')
        if localizacao_div:
            localizacao = localizacao_div.text.strip()
            localizacao = localizacao.split(',')[0].strip() 

        if "km de você" in localizacao.lower():
            localizacao = localizacao.replace("km de você", "").strip()
            if localizacao.endswith(','):
                localizacao = localizacao[:-1].strip()
            if not localizacao: 
                localizacao = "N/A - Distância relativa"

        # --- LÓGICA PARA EXTRAIR O RESUMO DA PÁGINA DE DETALHES ---
        if titulo != "N/A" and link_vaga != "N/A" and link_vaga.startswith("http"): # Garante que temos título e link válidos
            try:
                driver.get(link_vaga)
                time.sleep(random.uniform(3, 5)) # Tempo para a página de detalhes carregar

                # Nova instância do BeautifulSoup para analisar o HTML da PÁGINA DE DETALHES
                detail_soup = BeautifulSoup(driver.page_source, 'html.parser')

                # Tentar encontrar a tag <p> da descrição da vaga com a classe exata que você encontrou
                description_element = detail_soup.find('p', class_='mb-16 text-break white-space-pre-line')
                
                # Manter outras tentativas como fallback, caso a estrutura varie em outras páginas
                if not description_element:
                    description_element = detail_soup.find('div', class_='my-24 text-medium white-space-pre-line')
                if not description_element:
                    description_element = detail_soup.find('div', class_='box-body text-body')
                if not description_element:
                    description_element = detail_soup.find('div', class_='vacancy-description')
                
                if description_element:
                    resumo = description_element.get_text(separator=' ', strip=True)
                else:
                    # print(f"AVISO: Não encontrado elemento de descrição na página de detalhes: {link_vaga}. Verifique a classe.")
                    resumo = "Resumo não encontrado."

            except Exception as e:
                print(f"ERRO: Ocorreu um erro ao visitar ou extrair resumo de {link_vaga}: {e}")
                resumo = "Erro ao carregar resumo."
            finally:
                driver.back() 
                time.sleep(random.uniform(2, 4)) # Tempo para voltar à página de resultados
        else:
            # print(f"AVISO: Título ou link da vaga não encontrados, pulando visita à página de detalhes para o card {i+1}.")
            pass # Não imprimir para evitar excesso de logs

        # --- NOVA ADIÇÃO: Data da Coleta ---
        data_coleta = datetime.now().strftime('%Y-%m-%d %H:%M:%S') # Formato AAAA-MM-DD HH:MM:SS
        
        dados_vagas.append({
            'titulo': titulo,
            'empresa': empresa,
            'localizacao': localizacao,
            'link': link_vaga,
            'resumo': resumo,
            'data_coleta': data_coleta # <<< Adicionando a nova coluna aqui!
        })
        
        time.sleep(random.uniform(0.2, 0.8)) 

except Exception as e:
    print(f"Ocorreu um erro durante a coleta: {e}")
finally:
    print("Fechando o navegador...")
    driver.quit() 

# Converte a lista de dicionários em um DataFrame do Pandas
df_vagas = pd.DataFrame(dados_vagas)

# Exibe o DataFrame original (antes do processamento)
print("\nDados Coletados (DataFrame Original):")
print(df_vagas.head()) # Exibir apenas o cabeçalho para não poluir muito o log

# Salvar os dados brutos em um arquivo Excel na pasta 'data'
nome_arquivo_bruto = "data/vagas_infojobs_brutas.xlsx"
os.makedirs(os.path.dirname(nome_arquivo_bruto), exist_ok=True)
df_vagas.to_excel(nome_arquivo_bruto, index=False)

print(f"\nDados brutos salvos em '{nome_arquivo_bruto}' (formato Excel nativo).")
print(f"Total de vagas coletadas: {len(df_vagas)}")