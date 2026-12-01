from django.http import HttpResponse
from django.shortcuts import render
from django.template.loader import render_to_string


def page_not_found(request, exception):
    return render(request, "errors/404.html", status=404)


def server_error(request):
    html = render_to_string("errors/500.html")
    return HttpResponse(html, status=500, content_type="text/html")
