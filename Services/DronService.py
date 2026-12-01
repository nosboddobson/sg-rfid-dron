import datetime
import glob
import json
import os
import uuid
import win32wnet
from Services import MsSQL_Service
#import MsSQL_Service
from dotenv import load_dotenv
import pandas as pd

load_dotenv(override=True)


"""
    Function to retrieve the most recent CSV file in the specified folder.
    Returns the path of the latest CSV file found.
    
    examples:
    folder ="d:\\archivos"
    extension = "csv"

"""
def Obtener_Ultimo_Archivo_csv(folder,extension="csv"):

    #print (folder)
    archivos = os.listdir(folder)
    #print (archivos)
    # Filtrar solo los archivos de csv
    archivos_csv = [archivo for archivo in archivos if archivo.endswith("." +extension )]
    
    if not archivos_csv:
        print("No se encontraron archivos de Registros en la carpeta " & folder)
        return None

    # Encontrar el archivo más reciente
    ultimo_archivo = None
    fecha_ultimo_archivo = None
    for archivo in archivos_csv:
        ruta_completa = os.path.join(folder, archivo)
        fecha_creacion = datetime.datetime.fromtimestamp(os.path.getctime(ruta_completa))
        if fecha_ultimo_archivo is None or fecha_creacion > fecha_ultimo_archivo:
            ultimo_archivo = archivo
            fecha_ultimo_archivo = fecha_creacion

    #print("fecha_ultimo_archivo : ", fecha_ultimo_archivo)
    print("Ruta Ultimo Archivo : ", os.path.join(folder, ultimo_archivo))
    return os.path.join(folder, ultimo_archivo)



def actualizar_estado_inventario(ID, patio: int = None):
    
    #Ultimo_Archivo_Dron = Obtener_Ultimo_Archivo_csv(os.getenv('Dron_Folder'),"csv" )
   
    Ultimo_Archivo_Dron=MsSQL_Service.obtener_nombre_archivo(ID)
    try :
        #buscar ultimo archivo y limpiarlo
        if Ultimo_Archivo_Dron:
            Ultimo_Archivo_Dron_data = pd.read_csv(os.path.join(os.getenv('Dron_Folder'),Ultimo_Archivo_Dron ))
        
        Ultimo_Archivo_Dron_data = Ultimo_Archivo_Dron_data[Ultimo_Archivo_Dron_data['EPC'] != '00 00 00'] #eliminar filas sin lectura de tag
        Ultimo_Archivo_Dron_data = Ultimo_Archivo_Dron_data.drop_duplicates(subset=['EPC']) # eliminar filas duplicadas
        Ultimo_Archivo_Dron_data['EPC'] = Ultimo_Archivo_Dron_data['EPC'].str.replace(' ', '').str.lower() # llevar todo a minusculas

        #abrimon archivo generado por JD (carpeta segun ambiente del patio)
        #ruta_Archivo_JD = os.path.join(os.getenv('JD_DRON_FOLDER'), os.getenv('JD_DRON_FILE'))
        from Services import PatioConfig
        carpeta_jd = PatioConfig.carpeta_jd(patio) or os.getenv('JD_REMOTE_FOLDER')
        ruta_Archivo_JD = os.path.join(carpeta_jd, os.getenv('JD_DRON_FILE'))
        with open(ruta_Archivo_JD, 'r') as f:
            json_entrada = json.load(f)

        
        
        #Buscar coincidencias de tags en inventario y actualizar json de entrada con existencias
        
        if json_entrada['Inventario']:

            print ("archivo " +  os.getenv('JD_DRON_FILE') + " Leido con éxito." )

            for item in json_entrada['Inventario']:     
                match = Ultimo_Archivo_Dron_data[Ultimo_Archivo_Dron_data['EPC'] == str(item['NumeroEtiqueta']).replace(" ", "").lower()]
                del item['CoordenadaX']
                del item['CoordenadaY']
                del item['CoordenadaZ']
                if not match.empty:    
                    item['ResultadoConteo']="OK"
                    #print (item)
                else:
                    item['ResultadoConteo']="FALTANTE"
            
            NumeroConteo=str(item['NumeroConteo'])
            TransactionId=str(item['TransactionId'])
            #remover archivo de inventario ya utilizado para que no se sume con la siguiente llamada
            #borrar_archivos_en_carpeta(os.getenv('JD_DRON_FOLDER'))
            
            json_valid = json.dumps(json_entrada, ensure_ascii=True, indent=4)

            json_valid = json_valid.replace('"Inventario"', '"ARRAY_INPUT"')


            with open('output_Inventario.json', 'w') as outfile:
                outfile.write(json_valid)

            print ("Json de Inventario Creado")

            json_valid = json.loads(json_valid)

            return json_valid,NumeroConteo,TransactionId
        else:
            print ("archivo " +  os.getenv('JD_DRON_FILE') + " Vacío" )
            return None
        
    except Exception as e:
        print(f"Error Actualizando estdo Inventario. Error: {e}")
        return None

def Guardar_Json(json_entrada,folder,Prefix):


    try :
        with open(os.path.join(folder, datetime.datetime.now().strftime('%Y-%m-%d_%H_%M_%S')+ "-"+Prefix +".json"), 'w') as outfile:
            json.dump(json_entrada, outfile, indent=4)
            print("Archivo "+ datetime.datetime.now().strftime('%Y-%m-%d_%H_%M_%S')+ "-"+Prefix +".json"+ " creado con éxito")
            return "Archivo Json Creado con exito"
        
    except Exception as e:
        return None

def Guardar_json_como_csv(json_entrada,folder,Prefix):


    try :

        data_list = []
        for item in json_entrada['ARRAY_INPUT']:  # Adjust based on your JSON structure
            data_list.append(item)

        df = pd.DataFrame(data_list)
        df.to_csv(os.path.join(folder, datetime.datetime.now().strftime('%Y-%m-%d_%H_%M_%S')+ "-"+Prefix +".csv"), index=False)
        print("Archivo "+ datetime.datetime.now().strftime('%Y-%m-%d_%H_%M_%S')+ "-"+Prefix +".csv"+ " creado con éxito")
        return "Archivo Creado  CSV  con exito"
        
    except Exception as e:
        print(f"Error al guardar Json como CSV. Error: {e}")
        return None

def borrar_archivos_en_carpeta(carpeta):
    """
    Elimina todos los archivos en la carpeta especificada.

    :param carpeta: Ruta a la carpeta de la cual se eliminarán los archivos.
    """
    # Asegúrate de que la carpeta existe
    if not os.path.isdir(carpeta):
        print(f"La carpeta {carpeta} no existe.")
        return

    # Obtener la lista de todos los archivos en la carpeta
    archivos = glob.glob(os.path.join(carpeta, '*'))

    # Eliminar cada archivo
    for archivo in archivos:
        try:
            if os.path.isfile(archivo):  # Verificar si es un archivo
                os.remove(archivo)
                print(f"Archivo eliminado: {archivo}")
        except Exception as e:
            print(f"No se pudo eliminar el archivo {archivo}. Error: {e}")



def connect_to_share_folder(share_name, username, password):
    try:
        win32wnet.WNetAddConnection2(0, None, share_name, None, username, password)
    except Exception as e:
        print(f"Error connecting to share: {e}")

def disconnect_from_share_folder(share_name):
    try:
        win32wnet.WNetCancelConnection2(share_name, 0,0)
    except Exception as e:
        print(f"Error disconnecting from share: {e}")
        return None

def Limpiar_Archivos_Dron(df,DRON_FOLDER):
    """
    Procesa un DataFrame, detecta si contiene datos de más de un día
    basado en la columna 'Timestamp', y lo divide en DataFrames separados por día
    si es necesario.

    Args:
        df (pandas.DataFrame): El DataFrame original con los datos.
        DRON_FOLDER (str): Carpeta donde guardar los archivos limpios.

    Returns:
        list: Lista de nombres de archivos (str) creados.
    """
    # Verificar si la columna 'Timestamp' existe
    if 'Timestamp' not in df.columns:
        # Si no existe, crear una columna 'Timestamp' con la fecha y hora actual
        print("Advertencia: La columna 'Timestamp' no se encuentra en el archivo CSV. Se creará con la hora actual.")
        df['Timestamp'] = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    # Convertir la columna 'Timestamp' a datetime
    # Asumiendo el formato: 'YYYY-MM-DD HH:MM:SS'
    df['Timestamp_dt'] = pd.to_datetime(df['Timestamp'], format='%Y-%m-%d %H:%M:%S', errors='coerce')

    # Verificar si hubo errores en la conversión
    if df['Timestamp_dt'].isnull().any():
        print("Advertencia: Algunas fechas en 'Timestamp' no pudieron ser parseadas y se han marcado como NaT.")

    # Extraer la fecha (día) de la columna convertida
    df['Fecha'] = df['Timestamp_dt'].dt.date

    # Obtener las fechas únicas presentes
    fechas_unicas = df['Fecha'].dropna().unique()

    # Lista para almacenar los nombres de los archivos creados
    filenames_creados = []

    if len(fechas_unicas) > 1:
        # Hay más de una fecha, dividir el archivo
        print(f"Se encontraron {len(fechas_unicas)} fechas diferentes. Dividiendo el archivo...")
        for fecha in fechas_unicas:
            # Filtrar el DataFrame para la fecha actual
            df_fecha = df[df['Fecha'] == fecha].copy()

            # Opcional: Eliminar columnas auxiliares antes de guardar
            df_fecha.drop(columns=['Fecha', 'Timestamp_dt'], inplace=True, errors='ignore')

            # Generar un nuevo nombre de archivo basado en la fecha y un UUID
            unique_id = str(uuid.uuid4())
            # Formatear la fecha para incluirla en el nombre del archivo
            fecha_str = fecha.strftime('%Y-%m-%d')
            filename_fecha = f"{datetime.datetime.now().strftime('%Y-%m-%d_%H_%M_%S')}_{fecha_str}_{unique_id}_epc_records.csv"

            # Guardar el DataFrame filtrado en un nuevo archivo CSV
            filepath_fecha = os.path.join(DRON_FOLDER, filename_fecha)
            df_fecha.to_csv(filepath_fecha, index=False)
            filenames_creados.append(filename_fecha)

    else:
        # Solo hay una fecha, procesar como antes
        print(f"Solo se encontró una fecha: {fechas_unicas[0] if len(fechas_unicas) == 1 else 'N/A'}. Procesando como un solo archivo.")
        # Opcional: Eliminar columnas auxiliares antes de guardar si se van a guardar tal cual
        df_cleaned = df.drop(columns=['Fecha', 'Timestamp_dt'], inplace=False, errors='ignore')

        unique_id = str(uuid.uuid4())
        filename = f"{datetime.datetime.now().strftime('%Y-%m-%d_%H_%M_%S')}_{unique_id}_epc_records.csv"
        filepath_original = os.path.join(DRON_FOLDER, filename)
        df_cleaned.to_csv(filepath_original, index=False)
        filenames_creados.append(filename)

    return filenames_creados

    
if __name__ == "__main__":

    #test();
    #Obtener_Ultimo_Archivo()
    #file_path="jdbkp\\jsonout.txt"
    #with open(file_path, 'r') as f:
    #    data = json.load(f)
    
    #actualizar_estado_inventario()
    connect_to_share_folder(os.getenv('JD_REMOTE_FOLDER'),os.getenv('JD_REMOTE_FOLDER_USERNAME'),os.getenv('JD_REMOTE_FOLDER_PASSWORD'))
    borrar_archivos_en_carpeta(os.getenv('JD_REMOTE_FOLDER'))
    disconnect_from_share_folder(os.getenv('JD_REMOTE_FOLDER'))