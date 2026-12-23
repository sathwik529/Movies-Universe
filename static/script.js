// Movie Universe main JavaScript
// Currently most page scripts are inside their own HTML files.
// This file is kept safe so it does not break pages without matching elements.

document.addEventListener("DOMContentLoaded", function () {

    const searchBox = document.querySelector(".search");
    const cards = document.querySelectorAll(".card");

    if (searchBox && cards.length > 0) {

        searchBox.addEventListener("keyup", function () {

            let value = searchBox.value.toLowerCase();

            cards.forEach(function (card) {

                let titleElement = card.querySelector("h3");
                let genreElement = card.querySelector("p");

                if (!titleElement || !genreElement) {
                    return;
                }

                let title = titleElement.innerText.toLowerCase();
                let genre = genreElement.innerText.toLowerCase();

                if (title.includes(value) || genre.includes(value)) {
                    card.style.display = "block";
                } else {
                    card.style.display = "none";
                }

            });

        });

    }

});