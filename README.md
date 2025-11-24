# Peachpuff
Peachpuff is a distributed social networking platform that allows users to create posts, follow other users, and interact through likes and comments. The app supports node-to-node communication and shared content across different servers, enabling a federated social networking experience.

See [the web page](https://uofa-cmput404.github.io/general/project.html) for a full description of the project.

<img src="docs/stream.png" width="800" />

### Built With

![Python][Python-shield]
![HTML][HTML-shield]
![CSS][CSS-shield]
![JavaScript][JavaScript-shield]
![Django][Django-shield]
![Heroku][Heroku-shield]
![Postgres][Postgres-shield]
![Swagger][Swagger-shield]

## Installation 
Follow these steps to run the project locally:

1. Ensure you have **Python 3.13+** and **Node.js** installed
2. Install node dependencies:
   ```
   npm install
   ```
3. Install Python dependencies:
   ```
   pip install -r requirements.txt
   ```
4. Bundle frontend assets:
   ```
   npm run build
   ```
5. Change into the Django project directory:
   ```
   cd socialdistribution
   ```
6. Collect static files:
   ```
   python manage.py collectstatic
   ```
7. Apply migrations:
   ```
   python manage.py migrate
   ```
8. (Optional) Generate test data:
   ```
   python manage.py shell < generate_test_data.py
   ```
9. Start the server:
   ```
   python manage.py runserver
   ```

> [!NOTE]  
> If test data was generated, you can log in with:
> - Username: `user1`  
> - Password: `password1`

## Testing
Run the automated API tests using Django's test runner:
```
cd socialdistribution
source venv/bin/activate
python manage.py test peachpuff.tests
```

## API Docs
API documentation is available via Swagger.

**Production docs:**  
https://peachpuff-prod-73f30493a38c.herokuapp.com/api/docs/swagger/

**Local docs (when running the server locally):**  
http://127.0.0.1:8000/api/docs/swagger/

## Project Members

| Name             | CCID      |
| ---------------- | --------- |
| Nathan Correia   | ncorreia  |
| Daniil Zahoruiko | zahoruik  |
| Sandra Taskovic  | staskovi  |
| Nole Kjemhus     | kjemhus   |
| Natalie Boston   | bostonecb |
| Kaiden Keane     | kkeane    |

<p align="center">
  <a href="https://github.com/Nathan-Correia">
    <img src="https://avatars.githubusercontent.com/Nathan-Correia?v=4" width="60px"/>
  </a>
  <a href="https://github.com/daniil-zahoruiko">
    <img src="https://avatars.githubusercontent.com/daniil-zahoruiko?v=4" width="60px"/>
  </a>
  <a href="https://github.com/ServingCoder">
    <img src="https://avatars.githubusercontent.com/ServingCoder?v=4" width="60px"/>
  </a>
  <a href="https://github.com/Kjemhus">
    <img src="https://avatars.githubusercontent.com/Kjemhus?v=4" width="60px"/>
  </a>
  <a href="https://github.com/bostonecb">
    <img src="https://avatars.githubusercontent.com/bostonecb?v=4" width="60px"/>
  </a>
  <a href="https://github.com/kaiden-keane">
    <img src="https://avatars.githubusercontent.com/kaiden-keane?v=4" width="60px"/>
  </a>
</p>

## License
This project is licensed under the [MIT License](LICENSE).

## Copyright
Copyright &copy; 2025 Team Peachpuff

<!-- Markdown links -->
[Python-shield]: https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=fff
[HTML-shield]: https://img.shields.io/badge/HTML-%23E34F26.svg?logo=html5&logoColor=white
[CSS-shield]: https://img.shields.io/badge/CSS-639?logo=css&logoColor=fff
[JavaScript-shield]: https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=000
[Django-shield]: https://img.shields.io/badge/Django-%23092E20.svg?logo=django&logoColor=white
[Heroku-shield]: https://img.shields.io/badge/Heroku-430098?logo=heroku&logoColor=fffe
[Postgres-shield]: https://img.shields.io/badge/Postgres-%23316192.svg?logo=postgresql&logoColor=white
[Swagger-shield]: https://img.shields.io/badge/Swagger-85EA2D?logo=swagger&logoColor=173647
