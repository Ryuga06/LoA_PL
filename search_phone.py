#!/usr/bin/env python3
# BY: HACK UNDERWAY - Suite OSINT Completa

import os
import re
import json
import time
import requests
from colorama import Fore, init, Style
from dotenv import load_dotenv
from datetime import datetime
import phonenumbers
from phonenumbers import carrier, geocoder, timezone
import concurrent.futures
from urllib.parse import quote_plus

# Intentar importar fpdf para PDF
try:
    from fpdf import FPDF
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    print(f"{Fore.YELLOW}⚠️ fpdf no instalado. Los PDFs no se generarán.")
    print(f"{Fore.WHITE}   Instalar con: pip install fpdf")

# Load environment variables
load_dotenv()

# Initialize colorama
init(autoreset=True)

# ASCII Art
ascii_art = r"""
     .              .   .'.     \   /
   \   /      .'. .' '.'   '  -=  o  =-
 -=  o  =-  .'   '              / | \
   / | \                          |
     |                            |
     |                            |
     |                      .=====|
     |=====.                |.---.|
     |.---.|                ||=o=||
     ||=o=||                ||   ||
     ||   ||                ||   ||
     ||   ||                ||___||
     ||___||                |[:::]|
jgs  |[:::]|                '-----'
     '-----'
"""

class PhoneOSINT:
    def __init__(self):
        self.api_keys = {
            'numverify': os.getenv('NUMVERIFY_KEY', ''),
            'serpapi': os.getenv('SERPAPI_KEY', ''),
            'github': os.getenv('GITHUB_TOKEN', ''),
            'truecaller': os.getenv('TRUECALLER_TOKEN', ''),
            'hibp': os.getenv('HIBP_KEY', ''),
            'shodan': os.getenv('SHODAN_KEY', '')
        }

        self.results = {
            'phone_info': {},
            'numverify': None,
            'google': [],
            'github': [],
            'reddit': [],
            'duckduckgo': [],
            'truecaller': None,
            'hibp': [],
            'shodan': []
        }
        self.report_dir = "reports"
        
        # Crear directorio de reportes si no existe
        if not os.path.exists(self.report_dir):
            os.makedirs(self.report_dir)
        
    def validate_phone(self, number, region='pe'):
        """Validate and format phone number"""
        try:
            phone = phonenumbers.parse(number, region.upper())
            if not phonenumbers.is_valid_number(phone):
                return None
            
            info = {
                'international': phonenumbers.format_number(phone, phonenumbers.PhoneNumberFormat.INTERNATIONAL),
                'national': phonenumbers.format_number(phone, phonenumbers.PhoneNumberFormat.NATIONAL),
                'e164': phonenumbers.format_number(phone, phonenumbers.PhoneNumberFormat.E164),
                'country': geocoder.description_for_number(phone, 'en'),
                'carrier': carrier.name_for_number(phone, 'en'),
                'timezone': timezone.time_zones_for_number(phone)
            }
            return info
        except Exception as e:
            return None
    
    def check_numverify(self, phone_number, region='pe'):
        """Check phone using numverify API"""
        if not self.api_keys['numverify']:
            return None
            
        try:
            url = "http://apilayer.net/api/validate"
            params = {
                'access_key': self.api_keys['numverify'],
                'number': phone_number,
                'country_code': region.upper()
            }
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if data.get('valid'):
                    return {
                        'country': data.get('country_name'),
                        'location': data.get('location'),
                        'carrier': data.get('carrier'),
                        'line_type': data.get('line_type')
                    }
        except Exception as e:
            print(f"{Fore.RED}❌ Numverify: Error - {e}")
        return None
    
    def search_google(self, phone_number):
        """Search Google using SerpAPI"""
        if not self.api_keys['serpapi']:
            return []
            
        try:
            url = "https://serpapi.com/search"
            params = {
                'q': f'"{phone_number}" OR "{phone_number}" phone OR contacto OR celular',
                'api_key': self.api_keys['serpapi'],
                'num': 20,
                'gl': 'pe',
                'hl': 'es'
            }
            response = requests.get(url, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                results = []
                for item in data.get('organic_results', []):
                    results.append({
                        'title': item.get('title', 'Sin título'),
                        'link': item.get('link', ''),
                        'snippet': item.get('snippet', '')
                    })
                return results
        except Exception as e:
            print(f"{Fore.RED}❌ Google: Error - {e}")
        return []
    
    def search_duckduckgo(self, phone_number):
        """Search DuckDuckGo"""
        try:
            url = "https://api.duckduckgo.com/"
            params = {'q': f'"{phone_number}"', 'format': 'json', 'no_html': 1}
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                results = []
                if data.get('AbstractText'):
                    results.append({
                        'title': data.get('Abstract', 'Abstract'),
                        'link': data.get('AbstractURL', ''),
                        'snippet': data.get('AbstractText')[:200]
                    })
                return results
        except Exception as e:
            print(f"{Fore.RED}❌ DuckDuckGo: Error - {e}")
        return []
    
    def search_reddit(self, phone_number):
        """Search Reddit"""
        try:
            url = "https://www.reddit.com/r/all/search.json"
            params = {'q': f'"{phone_number}"', 'limit': 20}
            headers = {'User-Agent': 'Mozilla/5.0 (compatible; PhoneOSINT/1.0)'}
            
            response = requests.get(url, headers=headers, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                results = []
                for item in data.get('data', {}).get('children', []):
                    post = item.get('data', {})
                    results.append({
                        'title': post.get('title', 'Sin título'),
                        'subreddit': post.get('subreddit', ''),
                        'url': f"https://reddit.com{post.get('permalink', '')}",
                        'score': post.get('score', 0),
                        'created': datetime.fromtimestamp(post.get('created_utc', 0)).strftime('%Y-%m-%d')
                    })
                return results
        except Exception as e:
            print(f"{Fore.RED}❌ Reddit: Error - {e}")
        return []
    
    def search_github(self, phone_number):
        """Search GitHub"""
        if not self.api_keys['github']:
            return []
            
        try:
            url = "https://api.github.com/search/code"
            headers = {
                'Authorization': f'token {self.api_keys["github"]}',
                'Accept': 'application/vnd.github.v3+json'
            }
            params = {'q': f'"{phone_number}"'}
            
            response = requests.get(url, headers=headers, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                results = []
                for item in data.get('items', [])[:10]:
                    repo = item.get('repository', {})
                    results.append({
                        'repository': repo.get('full_name', 'Desconocido'),
                        'path': item.get('path', ''),
                        'url': item.get('html_url', ''),
                        'language': repo.get('language', ''),
                    })
                return results
        except Exception as e:
            print(f"{Fore.RED}❌ GitHub: Error - {e}")
        return []
    
    def search_truecaller(self, phone_number, region='pe'):
        """Search Truecaller via unofficial API (requires TRUECALLER_TOKEN)"""
        if not self.api_keys['truecaller']:
            return None

        try:
            url = "https://search5-noneu.truecaller.com/v2/search"
            params = {
                'q': phone_number,
                'countryCode': region.upper(),
                'type': 4,
                'locAddr': '',
                'encoding': 'json'
            }
            headers = {
                'Authorization': f'Bearer {self.api_keys["truecaller"]}',
                'User-Agent': 'Truecaller/11.75.5 (Android; U; en)',
                'Accept': 'application/json',
                'clientVersion': '11.75.5',
                'clientId': 'android-search'
            }

            response = requests.get(url, params=params, headers=headers, timeout=10)

            if response.status_code == 200:
                data = response.json()
                items = data.get('data', [])
                if items:
                    item = items[0]
                    addresses = item.get('addresses', [{}])
                    phones = item.get('phones', [{}])
                    return {
                        'name': item.get('name', 'Desconocido'),
                        'score': item.get('score', 0),
                        'city': addresses[0].get('city', '') if addresses else '',
                        'country': addresses[0].get('countryCode', '') if addresses else '',
                        'carrier': phones[0].get('carrier', '') if phones else '',
                        'line_type': phones[0].get('numberType', '') if phones else '',
                        'tags': item.get('tags', []),
                        'spam_score': item.get('spamInfo', {}).get('spamScore', 0)
                    }
        except Exception as e:
            print(f"{Fore.RED}❌ Truecaller: Error - {e}")
        return None

    def search_hibp(self, phone_number):
        """Search HaveIBeenPwned for phone number in data breaches (requires HIBP_KEY)"""
        if not self.api_keys['hibp']:
            return []

        try:
            phone_clean = phone_number.replace(' ', '').replace('-', '')
            url = f"https://haveibeenpwned.com/api/v3/breachedaccount/{quote_plus(phone_clean)}"
            headers = {
                'hibp-api-key': self.api_keys['hibp'],
                'User-Agent': 'SearchPhone-OSINT-Tool'
            }

            response = requests.get(url, headers=headers, params={'truncateResponse': 'false'}, timeout=15)

            if response.status_code == 200:
                data = response.json()
                return [
                    {
                        'name': b.get('Name', ''),
                        'domain': b.get('Domain', ''),
                        'date': b.get('BreachDate', ''),
                        'pwn_count': b.get('PwnCount', 0),
                        'data_classes': b.get('DataClasses', []),
                        'description': b.get('Description', '')[:200]
                    }
                    for b in data
                ]
            elif response.status_code == 429:
                print(f"{Fore.YELLOW}⚠️ HaveIBeenPwned: Rate limit alcanzado")
        except Exception as e:
            print(f"{Fore.RED}❌ HaveIBeenPwned: Error - {e}")
        return []

    def search_shodan(self, phone_number):
        """Search Shodan banners for references to the phone number (requires SHODAN_KEY)"""
        if not self.api_keys['shodan']:
            return []

        try:
            url = "https://api.shodan.io/shodan/host/search"
            params = {
                'key': self.api_keys['shodan'],
                'query': f'"{phone_number}"',
                'minify': False
            }

            response = requests.get(url, params=params, timeout=15)

            if response.status_code == 200:
                data = response.json()
                results = []
                for match in data.get('matches', [])[:10]:
                    location = match.get('location', {})
                    results.append({
                        'ip': match.get('ip_str', ''),
                        'port': match.get('port', ''),
                        'org': match.get('org', ''),
                        'country': location.get('country_name', ''),
                        'city': location.get('city', ''),
                        'hostnames': match.get('hostnames', []),
                        'product': match.get('product', ''),
                        'os': match.get('os', ''),
                        'banner': match.get('data', '')[:300] if match.get('data') else ''
                    })
                return results
            elif response.status_code == 401:
                print(f"{Fore.RED}❌ Shodan: API key inválida")
        except Exception as e:
            print(f"{Fore.RED}❌ Shodan: Error - {e}")
        return []

    def analyze_phone(self, number, region='pe'):
        """Main analysis function"""
        self.phone_number = number
        self.region = region
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        print(f"\n{Fore.CYAN}{'='*60}")
        print(f"{Fore.GREEN}📱 ANALIZANDO NÚMERO: {number}")
        print(f"{Fore.CYAN}{'='*60}\n")
        
        # Basic validation
        phone_info = self.validate_phone(number, region)
        if not phone_info:
            print(f"{Fore.RED}❌ Número de teléfono inválido")
            return
        
        self.results['phone_info'] = phone_info
        
        # Display basic info
        print(f"{Fore.GREEN}✅ Información básica:")
        print(f"{Fore.YELLOW}  📞 Internacional: {Fore.WHITE}{phone_info['international']}")
        print(f"{Fore.YELLOW}  🌍 País: {Fore.WHITE}{phone_info['country']}")
        print(f"{Fore.YELLOW}  📡 Operador: {Fore.WHITE}{phone_info['carrier']}")
        print(f"{Fore.YELLOW}  🕐 Zona Horaria: {Fore.WHITE}{', '.join(phone_info['timezone'])}")
        
        # Parallel API calls - SOLO LAS QUE FUNCIONAN
        print(f"\n{Fore.GREEN}🔍 Verificando en APIs...")
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=9) as executor:
            futures = {
                executor.submit(self.check_numverify, number, region): 'numverify',
                executor.submit(self.search_google, number): 'google',
                executor.submit(self.search_duckduckgo, number): 'duckduckgo',
                executor.submit(self.search_reddit, number): 'reddit',
                executor.submit(self.search_github, number): 'github',
                executor.submit(self.search_truecaller, number, region): 'truecaller',
                executor.submit(self.search_hibp, number): 'hibp',
                executor.submit(self.search_shodan, number): 'shodan'
            }

            DICT_SOURCES = {'numverify', 'truecaller'}

            for future in concurrent.futures.as_completed(futures):
                source = futures[future]
                try:
                    result = future.result(timeout=25)

                    if source in DICT_SOURCES:
                        if result:
                            self.results[source] = result
                            label = source.capitalize()
                            print(f"{Fore.GREEN}✅ {label}: OK")
                        else:
                            print(f"{Fore.YELLOW}⚠️ {source.capitalize()}: Sin datos")
                    else:
                        if result and len(result) > 0:
                            self.results[source] = result
                            print(f"{Fore.GREEN}✅ {source.capitalize()}: {len(result)} resultados")
                        else:
                            print(f"{Fore.YELLOW}⚠️ {source.capitalize()}: 0 resultados")

                except Exception as e:
                    print(f"{Fore.RED}❌ {source.capitalize()}: Error - {str(e)[:60]}")
        
        self.display_results()
        self.export_results()
        self.export_pdf()
    
    def display_results(self):
        """Display all collected results"""
        print(f"\n{Fore.CYAN}{'='*60}")
        print(f"{Fore.GREEN}📊 REPORTE COMPLETO")
        print(f"{Fore.CYAN}{'='*60}\n")
        
        # Numverify
        if self.results.get('numverify'):
            print(f"{Fore.YELLOW}📱 Numverify:")
            nv = self.results['numverify']
            if nv.get('carrier'):
                print(f"{Fore.WHITE}  Operador: {nv['carrier']}")
            if nv.get('line_type'):
                print(f"{Fore.WHITE}  Tipo: {nv['line_type']}")
            if nv.get('country'):
                print(f"{Fore.WHITE}  País: {nv['country']}")
            print()
        
        # Truecaller
        if self.results.get('truecaller'):
            tc = self.results['truecaller']
            print(f"{Fore.YELLOW}📞 TRUECALLER:")
            print(f"{Fore.WHITE}  Nombre: {tc.get('name', 'Desconocido')}")
            if tc.get('carrier'):
                print(f"{Fore.WHITE}  Operador: {tc['carrier']}")
            location = ', '.join(filter(None, [tc.get('city', ''), tc.get('country', '')]))
            if location:
                print(f"{Fore.WHITE}  Ubicación: {location}")
            if tc.get('line_type'):
                print(f"{Fore.WHITE}  Tipo de línea: {tc['line_type']}")
            spam = tc.get('spam_score', 0)
            if spam and spam > 0:
                print(f"{Fore.RED}  ⚠️ Spam Score: {spam}")
            if tc.get('tags'):
                print(f"{Fore.WHITE}  Tags: {', '.join(tc['tags'])}")
            print()

        # Google
        if self.results.get('google'):
            print(f"{Fore.YELLOW}🔎 GOOGLE:")
            for i, item in enumerate(self.results['google'][:5], 1):
                print(f"{Fore.WHITE}  {i}. {item.get('title', 'Sin título')[:100]}")
                if item.get('link'):
                    print(f"     {Fore.BLUE}🔗 {item['link'][:100]}")
                if item.get('snippet'):
                    print(f"     {Fore.CYAN}📝 {item['snippet'][:150]}...")
            print()
        
        # Reddit
        if self.results.get('reddit') and len(self.results['reddit']) > 0:
            print(f"{Fore.YELLOW}📝 REDDIT:")
            for i, post in enumerate(self.results['reddit'][:3], 1):
                print(f"{Fore.WHITE}  {i}. {post.get('title', 'Sin título')[:80]}")
                if post.get('url'):
                    print(f"     {Fore.BLUE}🔗 {post['url']}")
                if post.get('subreddit'):
                    print(f"     📊 r/{post['subreddit']} - Score: {post.get('score', 0)}")
            print()
        
        # GitHub
        if self.results.get('github') and len(self.results['github']) > 0:
            print(f"{Fore.YELLOW}💻 GITHUB:")
            for i, item in enumerate(self.results['github'][:3], 1):
                repo = item.get('repository', 'Desconocido')
                path = item.get('path', '')
                url = item.get('url', '')
                language = item.get('language', '')
                
                if repo:
                    display_name = f"{repo}"
                    if path:
                        display_name += f" -> {path}"
                    print(f"{Fore.WHITE}  {i}. {display_name[:100]}")
                if url:
                    print(f"     {Fore.BLUE}🔗 {url}")
                if language:
                    print(f"     💻 Lenguaje: {language}")
            print()
        
        # HaveIBeenPwned
        if self.results.get('hibp'):
            print(f"{Fore.YELLOW}🔓 HAVEIBEENPWNED:")
            print(f"{Fore.RED}  ⚠️ Número encontrado en {len(self.results['hibp'])} brecha(s) de datos:")
            for i, breach in enumerate(self.results['hibp'], 1):
                print(f"{Fore.WHITE}  {i}. {breach.get('name', 'Desconocido')} ({breach.get('date', 'Fecha desconocida')})")
                if breach.get('domain'):
                    print(f"     🌐 Dominio: {breach['domain']}")
                if breach.get('pwn_count'):
                    print(f"     👥 Afectados: {breach['pwn_count']:,}")
                if breach.get('data_classes'):
                    print(f"     📋 Datos expuestos: {', '.join(breach['data_classes'][:5])}")
            print()

        # Shodan
        if self.results.get('shodan'):
            print(f"{Fore.YELLOW}🔍 SHODAN:")
            for i, match in enumerate(self.results['shodan'][:5], 1):
                print(f"{Fore.WHITE}  {i}. {match.get('ip', '?')}:{match.get('port', '?')}")
                if match.get('org'):
                    print(f"     🏢 Org: {match['org']}")
                loc = ', '.join(filter(None, [match.get('city', ''), match.get('country', '')]))
                if loc:
                    print(f"     📍 Ubicación: {loc}")
                if match.get('product'):
                    print(f"     🖥️ Producto: {match['product']}")
                if match.get('hostnames'):
                    print(f"     🌐 Hostnames: {', '.join(match['hostnames'][:3])}")
            print()

        # Summary
        print(f"{Fore.CYAN}{'='*60}")
        print(f"{Fore.GREEN}📊 RESUMEN:")

        total_found = 0
        services = [
            ('Google', len(self.results.get('google', []))),
            ('Reddit', len(self.results.get('reddit', []))),
            ('GitHub', len(self.results.get('github', []))),
            ('DuckDuckGo', len(self.results.get('duckduckgo', []))),
            ('HaveIBeenPwned', len(self.results.get('hibp', []))),
            ('Shodan', len(self.results.get('shodan', [])))
        ]

        if self.results.get('truecaller'):
            print(f"{Fore.WHITE}  Truecaller: {self.results['truecaller'].get('name', 'Sin nombre')}")

        for name, count in services:
            if count > 0:
                print(f"{Fore.WHITE}  {name}: {count} resultados")
                total_found += count

        if total_found == 0 and not self.results.get('truecaller'):
            print(f"{Fore.YELLOW}  No se encontraron resultados en ninguna fuente")
        
        print(f"{Fore.YELLOW}\n  Total de resultados: {total_found}")
        print(f"{Fore.CYAN}{'='*60}\n")
        
        self.show_export_info()
    
    def show_export_info(self):
        """Mostrar información de los archivos exportados"""
        print(f"{Fore.GREEN}📄 Reportes guardados en: {self.report_dir}/")
        print(f"{Fore.WHITE}  JSON: {self.get_filename('json')}")
        print(f"{Fore.WHITE}  PDF:  {self.get_filename('pdf')}")
        print(f"{Fore.CYAN}{'='*60}\n")
    
    def get_filename(self, extension):
        """Generar nombre único para el reporte"""
        number_clean = self.phone_number.replace('+', '').replace(' ', '')
        return f"phone_{number_clean}_{self.timestamp}.{extension}"
    
    def clean_text(self, text):
        """Limpiar texto para PDF eliminando caracteres problemáticos"""
        if not text:
            return ""
        replacements = {
            '→': '->',
            '←': '<-',
            '•': '*',
            '★': '*',
            '✓': 'V',
            '✗': 'X',
            '⚠️': '!',
            '✅': '[OK]',
            '❌': '[X]',
        }
        for old, new in replacements.items():
            text = text.replace(old, new)
        text = text.encode('ascii', 'ignore').decode('ascii')
        return text
    
    def export_results(self):
        """Exportar resultados a JSON"""
        filename = os.path.join(self.report_dir, self.get_filename('json'))
        
        export_data = {
            'metadata': {
                'phone': self.phone_number,
                'region': self.region,
                'timestamp': datetime.now().isoformat(),
                'tool': 'SearchPhone OSINT'
            },
            'results': self.results
        }
        
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, indent=2, ensure_ascii=False)
            print(f"{Fore.GREEN}✅ JSON exportado: {filename}")
        except Exception as e:
            print(f"{Fore.RED}❌ Error exportando JSON: {e}")
    
    def export_pdf(self):
        """Exportar resultados a PDF"""
        if not PDF_AVAILABLE:
            print(f"{Fore.YELLOW}⚠️ PDF no generado (fpdf no instalado)")
            return
            
        try:
            filename = os.path.join(self.report_dir, self.get_filename('pdf'))
            
            pdf = FPDF()
            pdf.add_page()
            
            pdf.set_font("Arial", "B", 16)
            pdf.cell(190, 10, "SearchPhone OSINT - Reporte", ln=True, align='C')
            pdf.set_font("Arial", "", 10)
            pdf.cell(190, 6, f"Telefono: {self.phone_number}", ln=True)
            pdf.cell(190, 6, f"Region: {self.region.upper()}", ln=True)
            pdf.cell(190, 6, f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", ln=True)
            pdf.ln(5)
            
            pdf.set_draw_color(0, 0, 0)
            pdf.line(10, 40, 200, 40)
            pdf.ln(5)
            
            # Información básica
            pdf.set_font("Arial", "B", 12)
            pdf.cell(190, 8, "INFORMACION BASICA", ln=True)
            pdf.set_font("Arial", "", 10)
            
            phone_info = self.results.get('phone_info', {})
            if phone_info:
                pdf.cell(190, 6, f"  Internacional: {self.clean_text(phone_info.get('international', 'N/A'))}", ln=True)
                pdf.cell(190, 6, f"  Pais: {self.clean_text(phone_info.get('country', 'N/A'))}", ln=True)
                pdf.cell(190, 6, f"  Operador: {self.clean_text(phone_info.get('carrier', 'N/A'))}", ln=True)
                pdf.cell(190, 6, f"  Zona Horaria: {self.clean_text(', '.join(phone_info.get('timezone', ['N/A'])))}", ln=True)
            
            pdf.ln(5)
            
            # Numverify
            if self.results.get('numverify'):
                pdf.set_font("Arial", "B", 12)
                pdf.cell(190, 8, "NUMVERIFY", ln=True)
                pdf.set_font("Arial", "", 10)
                nv = self.results['numverify']
                if nv.get('carrier'):
                    pdf.cell(190, 6, f"  Operador: {self.clean_text(nv['carrier'])}", ln=True)
                if nv.get('line_type'):
                    pdf.cell(190, 6, f"  Tipo: {self.clean_text(nv['line_type'])}", ln=True)
                pdf.ln(5)
            
            # Truecaller
            if self.results.get('truecaller'):
                pdf.set_font("Arial", "B", 12)
                pdf.cell(190, 8, "TRUECALLER", ln=True)
                pdf.set_font("Arial", "", 10)
                tc = self.results['truecaller']
                pdf.cell(190, 6, f"  Nombre: {self.clean_text(tc.get('name', 'Desconocido'))}", ln=True)
                if tc.get('carrier'):
                    pdf.cell(190, 6, f"  Operador: {self.clean_text(tc['carrier'])}", ln=True)
                loc = ', '.join(filter(None, [tc.get('city', ''), tc.get('country', '')]))
                if loc:
                    pdf.cell(190, 6, f"  Ubicacion: {self.clean_text(loc)}", ln=True)
                if tc.get('spam_score', 0):
                    pdf.cell(190, 6, f"  ! Spam Score: {tc['spam_score']}", ln=True)
                pdf.ln(5)

            # Google
            if self.results.get('google'):
                pdf.set_font("Arial", "B", 12)
                pdf.cell(190, 8, "GOOGLE", ln=True)
                pdf.set_font("Arial", "", 10)
                for i, item in enumerate(self.results['google'][:5], 1):
                    title = self.clean_text(item.get('title', 'Sin titulo'))[:100]
                    link = self.clean_text(item.get('link', ''))
                    snippet = self.clean_text(item.get('snippet', ''))[:200]
                    
                    pdf.cell(190, 6, f"  {i}. {title}", ln=True)
                    if link:
                        pdf.set_font("Arial", "I", 8)
                        pdf.cell(190, 5, f"     URL: {link[:80]}", ln=True)
                        pdf.set_font("Arial", "", 10)
                    if snippet:
                        pdf.set_font("Arial", "I", 9)
                        pdf.multi_cell(190, 5, f"     {snippet}")
                        pdf.set_font("Arial", "", 10)
                    pdf.ln(2)
                pdf.ln(3)
            
            # Reddit
            if self.results.get('reddit') and len(self.results['reddit']) > 0:
                pdf.set_font("Arial", "B", 12)
                pdf.cell(190, 8, "REDDIT", ln=True)
                pdf.set_font("Arial", "", 10)
                for i, post in enumerate(self.results['reddit'][:3], 1):
                    title = self.clean_text(post.get('title', 'Sin titulo'))[:80]
                    url = self.clean_text(post.get('url', ''))
                    
                    pdf.cell(190, 6, f"  {i}. {title}", ln=True)
                    if url:
                        pdf.set_font("Arial", "I", 8)
                        pdf.cell(190, 5, f"     URL: {url}", ln=True)
                        pdf.set_font("Arial", "", 10)
                pdf.ln(3)
            
            # GitHub
            if self.results.get('github') and len(self.results['github']) > 0:
                pdf.set_font("Arial", "B", 12)
                pdf.cell(190, 8, "GITHUB", ln=True)
                pdf.set_font("Arial", "", 10)
                for i, item in enumerate(self.results['github'][:3], 1):
                    repo = self.clean_text(item.get('repository', 'Desconocido'))
                    path = self.clean_text(item.get('path', ''))
                    url = self.clean_text(item.get('url', ''))
                    
                    display = f"{repo}"
                    if path:
                        display += f" -> {path}"
                    pdf.cell(190, 6, f"  {i}. {display[:100]}", ln=True)
                    if url:
                        pdf.set_font("Arial", "I", 8)
                        pdf.cell(190, 5, f"     URL: {url}", ln=True)
                        pdf.set_font("Arial", "", 10)
                pdf.ln(3)
            
            # HaveIBeenPwned
            if self.results.get('hibp'):
                pdf.set_font("Arial", "B", 12)
                pdf.cell(190, 8, "HAVEIBEENPWNED - BRECHAS DE DATOS", ln=True)
                pdf.set_font("Arial", "", 10)
                pdf.cell(190, 6, f"  ! Numero en {len(self.results['hibp'])} brecha(s)", ln=True)
                for i, breach in enumerate(self.results['hibp'], 1):
                    name_b = self.clean_text(breach.get('name', 'Desconocido'))
                    date_b = self.clean_text(breach.get('date', ''))
                    domain_b = self.clean_text(breach.get('domain', ''))
                    pwn = breach.get('pwn_count', 0)
                    dc = self.clean_text(', '.join(breach.get('data_classes', [])[:5]))
                    pdf.cell(190, 6, f"  {i}. {name_b} ({date_b})", ln=True)
                    if domain_b:
                        pdf.cell(190, 6, f"     Dominio: {domain_b}", ln=True)
                    if pwn:
                        pdf.cell(190, 6, f"     Afectados: {pwn:,}", ln=True)
                    if dc:
                        pdf.set_font("Arial", "I", 9)
                        pdf.multi_cell(190, 5, f"     Datos: {dc}")
                        pdf.set_font("Arial", "", 10)
                    pdf.ln(2)
                pdf.ln(3)

            # Shodan
            if self.results.get('shodan'):
                pdf.set_font("Arial", "B", 12)
                pdf.cell(190, 8, "SHODAN", ln=True)
                pdf.set_font("Arial", "", 10)
                for i, match in enumerate(self.results['shodan'][:5], 1):
                    ip = self.clean_text(match.get('ip', ''))
                    port = str(match.get('port', ''))
                    org = self.clean_text(match.get('org', ''))
                    loc = self.clean_text(', '.join(filter(None, [match.get('city', ''), match.get('country', '')])))
                    product = self.clean_text(match.get('product', ''))
                    pdf.cell(190, 6, f"  {i}. {ip}:{port}", ln=True)
                    if org:
                        pdf.cell(190, 6, f"     Org: {org}", ln=True)
                    if loc:
                        pdf.cell(190, 6, f"     Ubicacion: {loc}", ln=True)
                    if product:
                        pdf.cell(190, 6, f"     Producto: {product}", ln=True)
                    pdf.ln(2)
                pdf.ln(3)

            # Resumen
            pdf.set_font("Arial", "B", 12)
            pdf.cell(190, 8, "RESUMEN", ln=True)
            pdf.set_font("Arial", "", 10)

            if self.results.get('truecaller'):
                pdf.cell(190, 6, f"  Truecaller: {self.clean_text(self.results['truecaller'].get('name', 'Sin nombre'))}", ln=True)

            total_found = 0
            services = ['google', 'reddit', 'github', 'duckduckgo', 'hibp', 'shodan']
            for source in services:
                count = len(self.results.get(source, []))
                if count > 0:
                    pdf.cell(190, 6, f"  {source.capitalize()}: {count} resultados", ln=True)
                    total_found += count
            
            pdf.cell(190, 6, f"\n  TOTAL DE RESULTADOS: {total_found}", ln=True)
            
            pdf.output(filename)
            print(f"{Fore.GREEN}✅ PDF exportado: {filename}")
            
        except Exception as e:
            print(f"{Fore.RED}❌ Error exportando PDF: {e}")

def main():
    # Imprimir ASCII art en verde
    print(Fore.GREEN + ascii_art)
    
    # Línea de donations con estilo llamativo
    print(f"{Fore.YELLOW}{Style.BRIGHT}☕ Donations: https://buymeacoffee.com/hackunderway{Style.RESET_ALL}")
    print()  # Línea en blanco para separar
    
    # Get input
    phone_number = input(Fore.GREEN + "📱 Introduce el número de teléfono: ")
    region = input(Fore.GREEN + "🌍 Introduce la región (ej. 'pe' para Perú): ")
    
    # Create analyzer instance
    analyzer = PhoneOSINT()
    
    # Analyze
    analyzer.analyze_phone(phone_number, region)

if __name__ == "__main__":
    main()