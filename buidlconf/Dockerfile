# Use the official AWS Lambda Python 3.8 base image
FROM public.ecr.aws/lambda/python:3.11

# Copy function code and requirements
COPY get_query_details.py ${LAMBDA_TASK_ROOT}
COPY requirements.txt ${LAMBDA_TASK_ROOT}

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Set the CMD to your handler
CMD ["get_query_details.lambda_handler"]
