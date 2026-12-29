#base image :python image (small version of it )
FROM python:3.11-slim
# the working folder it creates 
WORKDIR /app   
#uvicorn : web server that  runs fast API  
RUN pip install fastapi uvicorn httpx    
COPY node.py .
# the command that run on starting of the container
## host  0.0.0.0 accept connection from any where  
## run app  variable inside node.py 
CMD ["uvicorn", "node:app", "--host", "0.0.0.0", "--port", "5000"]