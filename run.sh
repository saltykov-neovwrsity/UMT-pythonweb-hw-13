#!/bin/bash

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${YELLOW}=== Contacts REST API Deployment Script for Ubuntu 24.04 ===${NC}"

if ! [ -x "$(command -v docker)" ]; then
    echo -e "${RED}Error: Docker is not installed.${NC}"
    echo -e "Please install Docker on Ubuntu 24.04 using these commands:"
    echo -e "${GREEN}sudo apt update && sudo apt install -y docker.io docker-compose-v2${NC}"
    echo -e "${GREEN}sudo usermod -aG docker \$USER && newgrp docker${NC}"
    exit 1
fi

if ! docker compose version &> /dev/null; then
    echo -e "${RED}Error: docker compose command is not available.${NC}"
    echo -e "Please install docker-compose-v2: ${GREEN}sudo apt install -y docker-compose-v2${NC}"
    exit 1
fi

if [ ! -f .env ]; then
    echo -e "${YELLOW}No .env file found. Creating .env from .env.example...${NC}"
    cp .env.example .env
    echo -e "${GREEN}.env file successfully created!${NC}"
    echo -e "${YELLOW}Please open .env and update your SMTP & Cloudinary secrets if needed.${NC}"
fi

echo -e "${YELLOW}Building and launching Docker containers...${NC}"

if ! docker compose up --build -d 2>/tmp/docker_err.log; then
    ERR_MSG=$(cat /tmp/docker_err.log)
    cat /tmp/docker_err.log
    
    if [[ "$ERR_MSG" == *"permission denied"* ]]; then
        echo -e "\n${RED}Error: Docker permission denied.${NC}"
        echo -e "Your current user ${YELLOW}$USER${NC} doesn't have permission to use Docker without sudo."
        echo -e "To fix this, please run this command in your terminal to apply group changes:"
        echo -e "${GREEN}sudo usermod -aG docker \$USER && newgrp docker${NC}"
        echo -e "\nAlternatively, you can just run this script with sudo:"
        echo -e "${GREEN}sudo ./run.sh${NC}"
    else
        echo -e "${RED}Failed to launch Docker containers. Please check logs.${NC}"
    fi
    exit 1
else
    echo -e "${GREEN}=== Successfully deployed! ===${NC}"
    echo -e "Web App URL: ${GREEN}http://localhost:8000${NC}"
    echo -e "Swagger Documentation: ${GREEN}http://localhost:8000/docs${NC}"
    echo -e "To view logs, run: ${YELLOW}docker compose logs -f web${NC}"
    echo -e "To stop containers, run: ${YELLOW}docker compose down${NC}"
fi
