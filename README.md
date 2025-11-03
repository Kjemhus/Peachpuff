[![Review Assignment Due Date](https://classroom.github.com/assets/deadline-readme-button-22041afd0340ce965d47ae6ef1cefeee28c7c493a6346c4f15d667ab976d596c.svg)](https://classroom.github.com/a/etkNZkSE)
CMPUT404-project-peachpuff
===================================

CMPUT404-project-peachpuff

See [the web page](https://uofa-cmput404.github.io/general/project.html) for a description of the project.

Make a distributed social network!

## instructions to build
1. setup dev environment with npm and python
2. run ```npm install``` to install the required packages
3. run ```pip install -r requirements.txt```
4. run ```npx esbuild ./webapp/markdown-renderer.js --bundle --minify --sourcemap --outfile=./socialdistribution/peachpuff/static/markdown-renderer.min.js```
5. go into the socialdistribution directory
6. run ```python manage.py collectstatic```
7. run ```python manage.py migrate```
8. to set test defaults in the database run:
```python manage.py shell < generate_test_data.py```
9. run ```python manage.py runserver``` to start the server

> if the test data was generated, you can you the following to log in:
> username: user1
> password: password 1

## API Docs: 

Our API documentation is now implemented via Swagger & Swagger UI, so once you are running the server, visit: http://127.0.0.1:8000/api/docs/swagger/ for the API documentation ([link](http://127.0.0.1:8000/api/docs/swagger/)).

## Testing

To run automated API tests, activate venv, go into the `socialdistribution` directory and run this command:
```python manage.py test peachpuff.tests```

## Members

* Nathan Correia - ncorreia
* Daniil Zahoruiko - zahoruik
* Sandra Taskovic - staskovi
* Nole Kjemhus - kjemhus
* Natalie Boston - bostonecb
* Kaiden Keane - kkeane

## License
This project is licensed under the [MIT License](LICENSE).

## Copyright
Copyright &copy; 2025 Team Peachpuff
