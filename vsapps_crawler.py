import csv
import requests
from bs4 import BeautifulSoup
import threading
import argparse
import os
import concurrent.futures
import time
from datetime import datetime

class vsapps1:
    def __init__(self, url, state, county, category, output_file_path, all_keys):
        self.url = url
        self.state = state
        self.county = county
        self.category = category
        self.output_file_path = output_file_path
        self.lock = threading.Lock()
        self.all_keys = all_keys

    def execute(self):
        try:
            page = 1
            while True:
                payload = f"method=find&pageSize=20&pageNumber={page}&state={self.state}&county={self.county}&accredCategory={self.category}&species="
                headers = {
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Cache-Control': 'max-age=0',
                    'Connection': 'keep-alive',
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'Origin': 'https://vsapps.aphis.usda.gov',
                    'Referer': 'https://vsapps.aphis.usda.gov/vsps/public/VetSearch.do',
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36',
                    'sec-ch-ua': '"Google Chrome";v="137", "Chromium";v="137", "Not/A)Brand";v="24"',
                    'sec-ch-ua-mobile': '?0',
                    'sec-ch-ua-platform': '"Windows"',
                }

                time.sleep(2)
                response = requests.post(self.url, headers=headers, data=payload)
                print(f"Status {response.status_code} for {self.county}, {self.state}, page {page}")
                if response.status_code != 200:
                    raise Exception(f"HTTP {response.status_code}")

                vet_details_list = self.extract_vet_details(response.text)
                if not vet_details_list:
                    break  # Stop if no more results

                for vet_details in vet_details_list:
                    vet_details['state'] = self.state
                    vet_details['county'] = self.county
                    vet_details['category'] = self.category
                    self.write_to_csv(vet_details)

                page += 1

        except Exception as e:
            print(f"Error: {e}")
            self.write_failed_link(str(e))

    def extract_vet_details(self, html_content):
        soup = BeautifulSoup(html_content, 'html.parser')
        vets = []
        for row in soup.select('#result tbody tr'):
            details = {}

            nested_table = row.find('table')
            if not nested_table:
                continue

            rows = nested_table.find_all('tr')
            for tr in rows:
                th = tr.find('td')
                if not th or not th.text.strip():
                    continue

                key = th.get_text(strip=True).replace(":", "").strip()
                value_td = th.find_next_sibling('td')
                value = value_td.get_text(separator=' ', strip=True) if value_td else ''

                if key == 'Accredited Veterinarian Name':
                    details['Accredited Veterinarian Name'] = value
                elif key == 'Business Name':
                    details['Business Name'] = value
                elif key == 'Address':
                    details['Address'] = value.replace('\xa0', ' ')
                elif key == 'Phone':
                    details['phone'] = value

            if details:
                vets.append(details)

        return vets

    def write_to_csv(self, vet_details):
        with self.lock:
            with open(self.output_file_path, mode='a', newline='', encoding='utf-8') as file:
                writer = csv.DictWriter(file, fieldnames=self.all_keys)
                if file.tell() == 0:
                    writer.writeheader()
                writer.writerow({key: vet_details.get(key, 'NA') for key in self.all_keys})

    def write_failed_link(self, error_message):
        print(f"Failed for {self.state}, {self.county}: {error_message}")

def read_csv(input_file_path):
    with open(input_file_path, mode='r', encoding='utf-8') as file:
        reader = csv.DictReader(file)
        return list(reader)

def main(input_file_path, output_file_path):
    all_keys = [
        "Accredited Veterinarian Name", "Business Name", "Address", "phone", "state", "county", "category"
    ]

    if not os.path.exists(output_file_path):
        with open(output_file_path, mode='w', encoding='utf-8') as file:
            writer = csv.DictWriter(file, fieldnames=all_keys)
            writer.writeheader()

    data = read_csv(input_file_path)
    with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
        for row in data:
            url = "https://vsapps.aphis.usda.gov/vsps/public/VetSearch.do"
            state = row['state']
            county = row['county']
            category = row['category']
            crawler = vsapps1(url, state, county, category, output_file_path, all_keys)
            executor.submit(crawler.execute)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('--input_file_path', type=str, required=True, help="Path to input CSV")
    parser.add_argument('--output_file_path', type=str, required=True, help="Path to output CSV")
    args = parser.parse_args()

    main(args.input_file_path, args.output_file_path)




# python vsapps_crawler.py --input_file_path="vsapps_input.csv" --output_file_path="vsapps_output.csv"

