function swalConfirm(selector, title, text) {
    document.querySelectorAll(selector).forEach(btn => {
        btn.addEventListener("click", function () {
            let form = this.closest("form");
            
            Swal.fire({
                title: title,
                text: text,
                icon: 'warning',
                showCancelButton: true,
                confirmButtonText: 'Ok',
                cancelButtonText: 'Batal'
            }).then((result) => {
                if (result.isConfirmed) {
                    form.submit();
                }
            });
        });
    });
}