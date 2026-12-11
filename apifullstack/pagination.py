from rest_framework.pagination import PageNumberPagination


class StablePagination(PageNumberPagination):
    page_size = 20
