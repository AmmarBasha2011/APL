from ipykernel.kernelapp import IPKernelApp
from .kernel import AplKernel

IPKernelApp.launch_instance(kernel_class=AplKernel)
