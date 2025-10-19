import psycopg2

conn = psycopg2.connect(host="localhost", dbname="safebank_dev", user="postgres", password="1010", port=5432)
if(conn):
 print("worksss")
cur = conn.cursor()

cur.execute("""
""")

conn.commit()

cur.close()
conn.close()